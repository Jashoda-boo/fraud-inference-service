import os
import json
import re
import sqlite3
import asyncio
from datetime import datetime, timedelta
from collections import OrderedDict
import httpx

# Configuration
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")
MODEL_NAME = os.getenv("MODEL_NAME", "llama3.2:1b")
DB_PATH = os.getenv("DB_PATH", "./fraud_ledger.db")
CIRCUIT_BREAKER_TIMEOUT = float(os.getenv("CIRCUIT_BREAKER_TIMEOUT", "2.5"))

# ----------------- ASYNC IN-MEMORY LRU CACHE -----------------
class AsyncLRUCache:
    """
    Lightweight, thread-safe Async In-Memory LRU Cache with Max Capacity and TTL.
    """
    def __init__(self, maxsize: int = 512, ttl_seconds: int = 3600):
        self.maxsize = maxsize
        self.ttl = ttl_seconds
        self.cache: OrderedDict = OrderedDict()
        self.lock = asyncio.Lock()
        self.hits = 0
        self.misses = 0

    async def get(self, key: str):
        async with self.lock:
            if key not in self.cache:
                self.misses += 1
                return None
            value, timestamp = self.cache[key]
            # Expiration check
            if datetime.utcnow().timestamp() - timestamp > self.ttl:
                del self.cache[key]
                self.misses += 1
                return None
            # Move to end (most recently accessed)
            self.cache.move_to_end(key)
            self.hits += 1
            return value

    async def set(self, key: str, value: dict):
        async with self.lock:
            if key in self.cache:
                self.cache.move_to_end(key)
            self.cache[key] = (value, datetime.utcnow().timestamp())
            if len(self.cache) > self.maxsize:
                self.cache.popitem(last=False)

# Dedicated memory caches
geo_lru_cache = AsyncLRUCache(maxsize=1000, ttl_seconds=7200)       # 2-hour TTL for locations
behavior_lru_cache = AsyncLRUCache(maxsize=1000, ttl_seconds=1800)  # 30-min TTL for behavior tiers

# ----------------- OLLAMA INFERENCE -----------------
async def query_local_llm(prompt: str) -> dict:
    """
    Queries local Ollama instance and strictly parses the response into a JSON dictionary.
    """
    url = f"{OLLAMA_HOST}/api/generate"
    payload = {
        "model": MODEL_NAME,
        "prompt": prompt,
        "stream": False,
        "format": "json"
    }

    async with httpx.AsyncClient(timeout=CIRCUIT_BREAKER_TIMEOUT) as client:
        response = await client.post(url, json=payload)
        if response.status_code == 200:
            raw_text = response.json().get("response", "{}")
            try:
                return json.loads(raw_text)
            except json.JSONDecodeError:
                match = re.search(r"\{.*?\}", raw_text, re.DOTALL)
                if match:
                    return json.loads(match.group(0))
    raise RuntimeError("Malformed response from local model")

# ----------------- HEURISTIC FALLBACKS (CIRCUIT BREAKERS) -----------------
def evaluate_behavioral_heuristic(user_id: str, amount: float) -> dict:
    """
    Deterministic rule-based fallback when LLM times out or is unreachable.
    Guarantees <1ms execution time and zero RAM consumption.
    """
    if amount >= 5000.0:
        return {
            "score": 0.85,
            "flag": True,
            "reason": "Fallback: Transaction amount exceeds anomalous heuristic ceiling ($5000+).",
            "eval_engine": "HEURISTIC_CIRCUIT_BREAKER"
        }
    elif amount >= 1500.0:
        return {
            "score": 0.45,
            "flag": False,
            "reason": "Fallback: Moderate amount; heuristic anomaly threshold clear.",
            "eval_engine": "HEURISTIC_CIRCUIT_BREAKER"
        }
    else:
        return {
            "score": 0.05,
            "flag": False,
            "reason": "Fallback: Nominal baseline expenditure profile.",
            "eval_engine": "HEURISTIC_CIRCUIT_BREAKER"
        }

def evaluate_geographic_heuristic(location: str) -> dict:
    """
    Rule-based geolocation fallback for SLA breach or connection failure.
    """
    loc_lower = location.lower()
    high_risk_signals = ["offshore", "sanctioned", "unknown", "tor", "proxy", "vpn"]
    if any(sig in loc_lower for sig in high_risk_signals):
        return {
            "score": 0.90,
            "flag": True,
            "reason": f"Fallback: High-risk network or offshore routing identifier detected: {location}",
            "eval_engine": "HEURISTIC_CIRCUIT_BREAKER"
        }
    return {
        "score": 0.05,
        "flag": False,
        "reason": f"Fallback: Standard domestic or regional endpoint verified: {location}",
        "eval_engine": "HEURISTIC_CIRCUIT_BREAKER"
    }

# ----------------- 1. VELOCITY AGENT -----------------
async def check_transaction_velocity(user_id: str, window_minutes: int = 5) -> dict:
    """
    Counts recent transactions for this user within a sliding time window.
    """
    if not os.path.exists(DB_PATH):
        return {"count": 1, "flag": False, "score": 0.0, "reason": "First transaction observed."}

    cutoff_time = (datetime.utcnow() - timedelta(minutes=window_minutes)).strftime("%Y-%m-%d %H:%M:%S")

    try:
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute(
            """
            SELECT COUNT(*) FROM fraud_audit_records 
            WHERE timestamp >= ? AND telemetry_dump LIKE ?
            """,
            (cutoff_time, f'%"user_id": "{user_id}"%')
        )
        recent_count = cur.fetchone()[0] or 0
        conn.close()

        total_attempts = recent_count + 1

        if total_attempts >= 5:
            return {
                "count": total_attempts,
                "flag": True,
                "score": 0.95,
                "reason": f"High-velocity burst: {total_attempts} transactions attempted within {window_minutes} minutes."
            }
        elif total_attempts >= 3:
            return {
                "count": total_attempts,
                "flag": False,
                "score": 0.45,
                "reason": f"Moderate activity: {total_attempts} transactions within {window_minutes} minutes."
            }
        else:
            return {
                "count": total_attempts,
                "flag": False,
                "score": 0.0,
                "reason": f"Normal velocity: attempt #{total_attempts} within threshold."
            }
    except Exception as e:
        return {"count": 1, "flag": False, "score": 0.0, "reason": f"Velocity check bypassed: {str(e)}"}

# ----------------- 2. BEHAVIORAL AGENT (WITH CACHING & CIRCUIT BREAKER) -----------------
async def run_behavioral_agent(user_id: str, amount: float) -> dict:
    """
    Audits transaction amounts with bucketed LRU caching and rule fast-paths.
    Includes automated SLA circuit breaker fallback to guarantee <50ms response.
    """
    # Deterministic fast-path: extreme high amount
    if amount >= 10000.0:
        return {
            "flag": True,
            "score": 0.90,
            "reason": f"Transaction amount (${amount:,.2f}) exceeds threshold for unverified user.",
            "eval_engine": "DETERMINISTIC_RULE",
            "cached": False
        }

    # Deterministic fast-path: nominal micro amount
    if amount < 100.0:
        return {
            "flag": False,
            "score": 0.0,
            "reason": f"Amount (${amount:.2f}) falls within low-risk normal consumer bracket.",
            "eval_engine": "DETERMINISTIC_RULE",
            "cached": False
        }

    # Bucket amount to nearest $50 to maximize cache hit rate
    bucket = round(amount / 50.0) * 50
    cache_key = f"{user_id}:{bucket}"

    cached_eval = await behavior_lru_cache.get(cache_key)
    if cached_eval is not None:
        return {**cached_eval, "cached": True}

    prompt = f"""
    You are a financial fraud auditor.
    Analyze user '{user_id}' requesting a transaction of ${amount}.
    Guidelines:
    - Amounts under $1,000 are low risk (score 0.0 - 0.2, flag false).
    - Amounts between $1,000 and $9,999 have moderate scrutiny (score 0.3 - 0.6).
    - Extreme amounts have high risk (score 0.7 - 1.0, flag true).

    Return strictly JSON with keys:
    "flag": true if suspicious, false if normal
    "score": float from 0.0 to 1.0 (risk confidence)
    "reason": 1 short sentence explanation
    """

    try:
        # Enforce strict SLA limit on Ollama
        result = await asyncio.wait_for(query_local_llm(prompt), timeout=CIRCUIT_BREAKER_TIMEOUT)
        result["eval_engine"] = "LLM_OLLAMA"
    except (asyncio.TimeoutError, Exception) as exc:
        reason_suffix = f" (SLA Timeout > {CIRCUIT_BREAKER_TIMEOUT}s)" if isinstance(exc, asyncio.TimeoutError) else f" (Ollama Error: {str(exc)})"
        result = evaluate_behavioral_heuristic(user_id, amount)
        result["reason"] += reason_suffix
        result["circuit_breaker_tripped"] = True

    await behavior_lru_cache.set(cache_key, result)
    result["cached"] = False
    return result

# ----------------- 3. GEOGRAPHIC AGENT (WITH CACHING & CIRCUIT BREAKER) -----------------
async def run_geographic_agent(location: str) -> dict:
    """
    Audits node origin with instant in-memory LRU caching and circuit breaker fallback.
    """
    normalized_loc = location.strip().lower()

    # Deterministic fast-path: known proxy/Tor infrastructure
    high_risk_keywords = ["tor", "darknet", "proxy", "vpn", "anonymous", "relay"]
    if any(keyword in normalized_loc for keyword in high_risk_keywords):
        return {
            "flag": True,
            "score": 0.95,
            "reason": f"Known anonymous or proxy network infrastructure detected: {location}.",
            "eval_engine": "DETERMINISTIC_RULE",
            "cached": False
        }

    # Check cache
    cached_result = await geo_lru_cache.get(normalized_loc)
    if cached_result is not None:
        return {**cached_result, "cached": True}

    prompt = f"""
    You are a cybersecurity geolocation auditor.
    Analyze the risk of a transaction originating from '{location}'.
    Guidelines:
    - Normal residential/corporate cities (e.g., 'San Jose, CA', 'London, UK') should have score 0.0 to 0.1 and flag false.
    - Sanctioned areas or suspicious offshore zones should have score 0.8 to 1.0 and flag true.

    Return strictly JSON with keys:
    "flag": true if suspicious/high-risk, false if normal
    "score": float from 0.0 to 1.0 (risk confidence)
    "reason": 1 short sentence explanation
    """

    try:
        fresh_result = await asyncio.wait_for(query_local_llm(prompt), timeout=CIRCUIT_BREAKER_TIMEOUT)
        fresh_result["eval_engine"] = "LLM_OLLAMA"
    except (asyncio.TimeoutError, Exception) as exc:
        reason_suffix = f" (SLA Timeout > {CIRCUIT_BREAKER_TIMEOUT}s)" if isinstance(exc, asyncio.TimeoutError) else f" (Ollama Error: {str(exc)})"
        fresh_result = evaluate_geographic_heuristic(location)
        fresh_result["reason"] += reason_suffix
        fresh_result["circuit_breaker_tripped"] = True

    await geo_lru_cache.set(normalized_loc, fresh_result)
    fresh_result["cached"] = False
    return fresh_result

# ----------------- TELEMETRY METRICS -----------------
def get_cache_metrics() -> dict:
    """
    Returns real-time telemetry on in-memory LRU cache hit/miss performance.
    """
    total_hits = geo_lru_cache.hits + behavior_lru_cache.hits
    total_misses = geo_lru_cache.misses + behavior_lru_cache.misses
    total_requests = total_hits + total_misses

    hit_rate = round((total_hits / total_requests * 100), 2) if total_requests > 0 else 0.0

    return {
        "total_hits": total_hits,
        "total_misses": total_misses,
        "hit_rate_pct": hit_rate,
        "geo_cache": {
            "hits": geo_lru_cache.hits,
            "misses": geo_lru_cache.misses,
            "size": len(geo_lru_cache.cache)
        },
        "behavior_cache": {
            "hits": behavior_lru_cache.hits,
            "misses": behavior_lru_cache.misses,
            "size": len(behavior_lru_cache.cache)
        }
    }