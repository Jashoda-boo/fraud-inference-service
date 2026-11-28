import asyncio
from contextlib import asynccontextmanager
import hashlib
import io
import json
import os
import sqlite3
import time
import uuid
from datetime import datetime
from typing import Optional, List

from fastapi import FastAPI, HTTPException, BackgroundTasks, Query, Response
from fastapi.responses import StreamingResponse
import pandas as pd
from prometheus_client import Counter, Histogram, Gauge, generate_latest, CONTENT_TYPE_LATEST
from pydantic import BaseModel, Field

# Database, Agent, and Notification Imports
try:
    from database import init_db, AsyncSessionLocal, FraudAuditRecord
    from app.agents import (
        run_behavioral_agent,
        run_geographic_agent,
        check_transaction_velocity,
        get_cache_metrics
    )
    from app.notifications import dispatch_fraud_alert
except ImportError:
    from .database import init_db, AsyncSessionLocal, FraudAuditRecord
    from .agents import (
        run_behavioral_agent,
        run_geographic_agent,
        check_transaction_velocity,
        get_cache_metrics
    )
    try:
        from notifications import dispatch_fraud_alert
    except ImportError:
        from .notifications import dispatch_fraud_alert

DB_PATH = os.getenv("DB_PATH", "./fraud_ledger.db")
GENESIS_HASH = "0000000000000000000000000000000000000000000000000000000000000000"

# ----------------- ASYNC WRITE BUFFER & CHAIN STATE -----------------
BATCH_MAX_SIZE = 50
BATCH_FLUSH_INTERVAL_SEC = 0.5

AUDIT_WRITE_QUEUE: asyncio.Queue[FraudAuditRecord] = asyncio.Queue(maxsize=10000)
CHAIN_STATE_LOCK = asyncio.Lock()
LATEST_CHAIN_HASH: str = GENESIS_HASH

BUFFER_TELEMETRY = {
    "enqueued_total": 0,
    "flushed_total": 0,
    "batches_committed": 0,
    "last_flush_utc": None
}

# ----------------- PROMETHEUS TELEMETRY COLLECTORS -----------------
PROM_REQUESTS_TOTAL = Counter(
    "fraud_inference_requests_total",
    "Total fraud inference evaluations processed",
    ["decision"]
)
PROM_INFERENCE_LATENCY = Histogram(
    "fraud_inference_latency_seconds",
    "End-to-end multi-agent inference latency in seconds",
    buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0)
)
PROM_RISK_SCORE = Histogram(
    "fraud_composite_risk_score",
    "Distribution of computed composite fraud risk scores",
    buckets=(0.1, 0.2, 0.3, 0.4, 0.5, 0.65, 0.8, 0.9, 1.0)
)
PROM_WRITE_QUEUE_DEPTH = Gauge(
    "fraud_audit_write_queue_depth",
    "Current number of audit records buffered in memory awaiting SQLite flush"
)
PROM_BATCH_COMMITS_TOTAL = Counter(
    "fraud_audit_batch_commits_total",
    "Total atomic micro-batch transactions committed to SQLite"
)
PROM_CACHE_OPERATIONS = Gauge(
    "fraud_lru_cache_entries",
    "Live LRU cache telemetry counters",
    ["metric"]
)


def compute_record_hash(
    prev_hash: str,
    txn_id: str,
    decision: str,
    risk_score: float,
    timestamp_str: str
) -> str:
    """
    Computes an immutable SHA-256 digest linking this audit event to its predecessor.
    """
    payload = f"{prev_hash}|{txn_id}|{decision}|{risk_score:.2f}|{timestamp_str}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def load_initial_chain_tail() -> str:
    """
    Bootstraps the in-memory cryptographic tail pointer from SQLite on startup.
    """
    if not os.path.exists(DB_PATH):
        return GENESIS_HASH

    try:
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute("SELECT audit_hash FROM fraud_audit_records ORDER BY rowid DESC LIMIT 1")
        row = cur.fetchone()
        conn.close()
        return row[0] if row and row[0] else GENESIS_HASH
    except Exception:
        return GENESIS_HASH


async def flush_records_to_sqlite(batch: List[FraudAuditRecord]) -> None:
    """
    Commits a micro-batch of audit records in a single atomic SQLite transaction.
    """
    if not batch:
        return

    async with AsyncSessionLocal() as session:
        async with session.begin():
            session.add_all(batch)
        await session.commit()

    BUFFER_TELEMETRY["flushed_total"] += len(batch)
    BUFFER_TELEMETRY["batches_committed"] += 1
    BUFFER_TELEMETRY["last_flush_utc"] = datetime.utcnow().isoformat()

    PROM_BATCH_COMMITS_TOTAL.inc()
    PROM_WRITE_QUEUE_DEPTH.set(AUDIT_WRITE_QUEUE.qsize())


async def batch_ledger_writer_worker() -> None:
    """
    Background worker that drains AUDIT_WRITE_QUEUE in micro-batches
    (up to BATCH_MAX_SIZE or every BATCH_FLUSH_INTERVAL_SEC).
    """
    while True:
        try:
            first_record = await AUDIT_WRITE_QUEUE.get()
            batch = [first_record]

            deadline = asyncio.get_running_loop().time() + BATCH_FLUSH_INTERVAL_SEC

            while len(batch) < BATCH_MAX_SIZE:
                remaining = deadline - asyncio.get_running_loop().time()
                if remaining <= 0:
                    break
                try:
                    next_record = await asyncio.wait_for(
                        AUDIT_WRITE_QUEUE.get(), timeout=remaining
                    )
                    batch.append(next_record)
                except asyncio.TimeoutError:
                    break

            await flush_records_to_sqlite(batch)

            for _ in batch:
                AUDIT_WRITE_QUEUE.task_done()

        except asyncio.CancelledError:
            remaining_batch = []
            while not AUDIT_WRITE_QUEUE.empty():
                remaining_batch.append(AUDIT_WRITE_QUEUE.get_nowait())
                AUDIT_WRITE_QUEUE.task_done()
            if remaining_batch:
                await flush_records_to_sqlite(remaining_batch)
            break
        except Exception as e:
            print(f"❌ [WRITE BUFFER] Batch flush error: {str(e)}")
            await asyncio.sleep(0.2)


# ----------------- LIFECYCLE (FASTAPI LIFESPAN) -----------------
@asynccontextmanager
async def lifespan(app: FastAPI):
    global LATEST_CHAIN_HASH
    print("🔄 [DATABASE] Initializing schema and bootstrapping SHA-256 chain tail...")
    await init_db()
    LATEST_CHAIN_HASH = load_initial_chain_tail()
    print(f"✅ [CHAIN] Anchored at tail hash: {LATEST_CHAIN_HASH[:16]}...")

    writer_task = asyncio.create_task(batch_ledger_writer_worker())
    print("🚀 [WRITE BUFFER] Asynchronous micro-batch ledger writer active.")
    print("📊 [OBSERVABILITY] Prometheus /metrics endpoint exposed.")

    yield

    print("🛑 [WRITE BUFFER] Draining remaining audit records before shutdown...")
    writer_task.cancel()
    try:
        await writer_task
    except asyncio.CancelledError:
        pass
    print("✅ [WRITE BUFFER] Shutdown flush complete.")


app = FastAPI(
    title="Multi-Agent Fraud Inference & Audit Ledger Engine",
    version="1.6.0",
    lifespan=lifespan
)


# ----------------- DATA MODELS -----------------
class TransactionRequest(BaseModel):
    transaction_id: str = Field(default_factory=lambda: f"TXN_{uuid.uuid4().hex[:10].upper()}")
    user_id: str
    amount: float
    location: str


# ----------------- INFERENCE PIPELINE -----------------
@app.post("/predict")
async def predict_fraud(payload: TransactionRequest, background_tasks: BackgroundTasks):
    """
    Concurrent Multi-Agent Pipeline with non-blocking SHA-256 hash chaining,
    asynchronous micro-batch ledger buffering, and Prometheus telemetry.
    """
    global LATEST_CHAIN_HASH
    start_time = time.perf_counter()

    try:
        # 1. Concurrent Execution: Query all three audit mechanisms simultaneously
        velocity_data, behavioral_data, geographic_data = await asyncio.gather(
            check_transaction_velocity(payload.user_id, window_minutes=5),
            run_behavioral_agent(payload.user_id, payload.amount),
            run_geographic_agent(payload.location)
        )

        # 2. Extract numerical scores and flags safely
        v_score = float(velocity_data.get("score", 0.0))
        b_score = float(behavioral_data.get("score", 0.0))
        g_score = float(geographic_data.get("score", 0.0))

        v_flag = bool(velocity_data.get("flag", False))
        b_flag = bool(behavioral_data.get("flag", False))
        g_flag = bool(geographic_data.get("flag", False))

        # 3. Weighted Consensus Engine: 40% Behavioral, 30% Velocity, 30% Geographic
        composite_risk = round((b_score * 0.40) + (v_score * 0.30) + (g_score * 0.30), 2)

        is_fraud = (
            composite_risk >= 0.65
            or v_flag
            or (b_flag and b_score >= 0.85)
            or (g_flag and g_score >= 0.85)
        )
        decision = "FRAUD" if is_fraud else "APPROVED"

        breakdown = {
            "velocity": velocity_data,
            "behavioral": behavioral_data,
            "geographic": geographic_data
        }

        # 4. Trigger Webhook Alert in background if flagged as FRAUD
        if is_fraud:
            background_tasks.add_task(
                dispatch_fraud_alert,
                transaction_id=payload.transaction_id,
                user_id=payload.user_id,
                amount=payload.amount,
                location=payload.location,
                risk_score=composite_risk,
                breakdown=breakdown
            )

        # 5. Atomic In-Memory Hash Chaining + Non-Blocking Queue Enqueue
        async with CHAIN_STATE_LOCK:
            prev_hash = LATEST_CHAIN_HASH
            now_dt = datetime.utcnow()
            now_str = now_dt.strftime("%Y-%m-%d %H:%M:%S")

            current_audit_hash = compute_record_hash(
                prev_hash=prev_hash,
                txn_id=payload.transaction_id,
                decision=decision,
                risk_score=composite_risk,
                timestamp_str=now_str
            )
            LATEST_CHAIN_HASH = current_audit_hash

            new_record = FraudAuditRecord(
                timestamp=now_dt,
                transaction_id=payload.transaction_id,
                decision=decision,
                risk_score=composite_risk,
                previous_hash=prev_hash,
                audit_hash=current_audit_hash,
                telemetry_dump={
                    "user_id": payload.user_id,
                    "amount": payload.amount,
                    "location": payload.location,
                    "velocity_agent": velocity_data,
                    "behavioral_agent": behavioral_data,
                    "geographic_agent": geographic_data,
                    "consensus_formula": (
                        f"(0.40 * {b_score}) + (0.30 * {v_score}) + "
                        f"(0.30 * {g_score}) = {composite_risk}"
                    )
                }
            )
            await AUDIT_WRITE_QUEUE.put(new_record)
            BUFFER_TELEMETRY["enqueued_total"] += 1

        # 6. Record Prometheus Operational Telemetry
        elapsed_sec = time.perf_counter() - start_time
        PROM_WRITE_QUEUE_DEPTH.set(AUDIT_WRITE_QUEUE.qsize())
        PROM_REQUESTS_TOTAL.labels(decision=decision).inc()
        PROM_RISK_SCORE.observe(composite_risk)
        PROM_INFERENCE_LATENCY.observe(elapsed_sec)

        return {
            "transaction_id": payload.transaction_id,
            "user_id": payload.user_id,
            "fraud_probability": composite_risk,
            "is_fraud": is_fraud,
            "status": decision,
            "latency_ms": round(elapsed_sec * 1000, 2),
            "audit_hash": current_audit_hash,
            "previous_hash": prev_hash,
            "agent_breakdown": breakdown
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Pipeline Error: {str(e)}")


# ----------------- AUDIT LEDGER & TELEMETRY ENDPOINTS -----------------
@app.get("/audit/summary")
async def get_ledger_summary_metrics():
    """
    Summary analytics report combining SQLite metrics, LRU cache telemetry,
    and async write buffer health.
    """
    cache_stats = get_cache_metrics()
    buffer_stats = {
        **BUFFER_TELEMETRY,
        "pending_in_queue": AUDIT_WRITE_QUEUE.qsize(),
        "batch_max_size": BATCH_MAX_SIZE,
        "flush_interval_sec": BATCH_FLUSH_INTERVAL_SEC
    }

    default_response = {
        "total_monitored_operations": 0,
        "approved_operations": 0,
        "flagged_fraud_vectors": 0,
        "average_risk_index": 0.0,
        "fraud_rate_percentage": 0.0,
        "cache_telemetry": cache_stats,
        "write_buffer_telemetry": buffer_stats
    }

    if not os.path.exists(DB_PATH):
        return default_response

    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()

        cursor.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='fraud_audit_records'"
        )
        if not cursor.fetchone():
            conn.close()
            return default_response

        cursor.execute("""
            SELECT 
                COUNT(*) as total,
                SUM(CASE WHEN UPPER(decision) = 'FRAUD' THEN 1 ELSE 0 END) as fraud_count,
                SUM(CASE WHEN UPPER(decision) = 'APPROVED' THEN 1 ELSE 0 END) as approved_count,
                AVG(risk_score) as avg_risk
            FROM fraud_audit_records
        """)
        row = cursor.fetchone()
        conn.close()

        total = row[0] or 0
        fraud_count = row[1] or 0
        approved_count = row[2] or 0
        avg_risk = round(float(row[3] or 0.0), 2)
        fraud_rate = round((fraud_count / total * 100), 2) if total > 0 else 0.0

        return {
            "total_monitored_operations": total,
            "approved_operations": approved_count,
            "flagged_fraud_vectors": fraud_count,
            "average_risk_index": avg_risk,
            "fraud_rate_percentage": fraud_rate,
            "cache_telemetry": cache_stats,
            "write_buffer_telemetry": buffer_stats
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to calculate ledger metrics: {str(e)}")


@app.get("/audit/ledger")
async def get_audit_ledger_report(
    decision: Optional[str] = Query(None, description="Filter: 'FRAUD' or 'APPROVED'"),
    min_risk: float = Query(0.0, ge=0.0, le=1.0, description="Minimum risk score threshold"),
    limit: int = Query(50, ge=1, le=500, description="Max records to return")
):
    """
    Retrieve audit trail ledger logs ordered by latest rowid.
    """
    if not os.path.exists(DB_PATH):
        return {"total_queried": 0, "records": []}

    try:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        query = "SELECT rowid, * FROM fraud_audit_records WHERE risk_score >= ?"
        params = [min_risk]

        if decision and decision.upper() in ["FRAUD", "APPROVED"]:
            query += " AND UPPER(decision) = ?"
            params.append(decision.upper())

        query += " ORDER BY rowid DESC LIMIT ?"
        params.append(limit)

        cursor.execute(query, params)
        rows = cursor.fetchall()
        conn.close()

        records = [dict(row) for row in rows]

        return {
            "total_queried": len(records),
            "filter_criteria": {
                "decision": decision,
                "min_risk": min_risk,
                "limit": limit
            },
            "records": records
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch audit ledger: {str(e)}")


# ----------------- REPLAY & CRYPTOGRAPHIC VERIFICATION -----------------
@app.get("/audit/replay/{transaction_id}")
async def replay_audit_transaction(transaction_id: str):
    """
    Deterministically replays and cryptographically verifies an audit record.
    """
    if not os.path.exists(DB_PATH):
        raise HTTPException(status_code=404, detail="Audit ledger database not found.")

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """
        SELECT rowid, timestamp, transaction_id, decision, risk_score, audit_hash, telemetry_dump, previous_hash 
        FROM fraud_audit_records 
        WHERE transaction_id = ?
        """,
        (transaction_id,)
    )
    row = cur.fetchone()
    conn.close()

    if not row:
        raise HTTPException(status_code=404, detail=f"Transaction {transaction_id} not found in ledger.")

    r_rowid, timestamp, txn_id, recorded_decision, recorded_score, recorded_hash, raw_telemetry, recorded_prev_hash = row

    try:
        telemetry = json.loads(raw_telemetry) if isinstance(raw_telemetry, str) else raw_telemetry

        v_data = telemetry.get("velocity_agent", {})
        b_data = telemetry.get("behavioral_agent", {})
        g_data = telemetry.get("geographic_agent", {})

        v_score = float(v_data.get("score", 0.0))
        b_score = float(b_data.get("score", 0.0))
        g_score = float(g_data.get("score", 0.0))

        v_flag = bool(v_data.get("flag", False))
        b_flag = bool(b_data.get("flag", False))
        g_flag = bool(g_data.get("flag", False))

        recalculated_score = round((b_score * 0.40) + (v_score * 0.30) + (g_score * 0.30), 2)

        is_fraud = (
            recalculated_score >= 0.65
            or v_flag
            or (b_flag and b_score >= 0.85)
            or (g_flag and g_score >= 0.85)
        )
        expected_decision = "FRAUD" if is_fraud else "APPROVED"

        score_intact = abs(recalculated_score - float(recorded_score)) <= 0.02
        decision_intact = (expected_decision == recorded_decision)

        is_chained_record = bool(recorded_prev_hash and len(str(recorded_hash)) == 64)

        if is_chained_record:
            ts_str = str(timestamp).split(".")[0]
            recomputed_hash = compute_record_hash(
                prev_hash=recorded_prev_hash,
                txn_id=txn_id,
                decision=recorded_decision,
                risk_score=float(recorded_score),
                timestamp_str=ts_str
            )
            hash_intact = (recomputed_hash == recorded_hash)
        else:
            recomputed_hash = "LEGACY_UUID_RECORD_PRE_CHAIN"
            hash_intact = bool(recorded_hash and len(str(recorded_hash)) >= 8)

        is_verified = score_intact and decision_intact and hash_intact

        return {
            "rowid": r_rowid,
            "transaction_id": txn_id,
            "timestamp": timestamp,
            "verification_status": "VERIFIED" if is_verified else "TAMPER_DETECTED",
            "cryptographic_proof": {
                "chain_mode": "SHA256_HASH_CHAIN" if is_chained_record else "LEGACY_PRE_CHAIN",
                "recorded_previous_hash": recorded_prev_hash,
                "recorded_audit_hash": recorded_hash,
                "recomputed_audit_hash": recomputed_hash,
                "hash_valid": hash_intact
            },
            "mathematical_audit": {
                "recorded_risk_score": float(recorded_score),
                "recalculated_risk_score": recalculated_score,
                "score_match": score_intact,
                "recorded_decision": recorded_decision,
                "recalculated_decision": expected_decision,
                "decision_match": decision_intact
            }
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Replay computation failed: {str(e)}")


@app.get("/audit/verify-chain")
async def verify_entire_ledger_chain():
    """
    Validates the cryptographic SHA-256 hash chain across the entire SQLite ledger
    in exact insertion order (ORDER BY rowid ASC).
    """
    if not os.path.exists(DB_PATH):
        return {"status": "EMPTY_LEDGER", "total_records": 0, "chain_valid": True}

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("""
        SELECT rowid, timestamp, transaction_id, decision, risk_score, audit_hash, previous_hash 
        FROM fraud_audit_records 
        ORDER BY rowid ASC
    """)
    rows = cur.fetchall()
    conn.close()

    if not rows:
        return {"status": "EMPTY_LEDGER", "total_records": 0, "chain_valid": True}

    tampered_records = []
    chained_count = 0
    legacy_count = 0
    expected_prev = None

    for row in rows:
        r_rowid, ts, txn_id, decision, score, recorded_hash, stored_prev = row

        if not stored_prev or len(str(recorded_hash)) != 64:
            legacy_count += 1
            expected_prev = recorded_hash
            continue

        chained_count += 1
        ts_str = str(ts).split(".")[0]

        if chained_count == 1:
            valid_anchor = stored_prev in (GENESIS_HASH, expected_prev)
            if not valid_anchor:
                tampered_records.append({
                    "rowid": r_rowid,
                    "transaction_id": txn_id,
                    "issue": "Invalid chain anchor on first SHA-256 record."
                })
        else:
            if stored_prev != expected_prev:
                tampered_records.append({
                    "rowid": r_rowid,
                    "transaction_id": txn_id,
                    "issue": (
                        f"Broken chain pointer: expected previous hash "
                        f"{str(expected_prev)[:12]}..., got {str(stored_prev)[:12]}..."
                    )
                })

        expected_hash = compute_record_hash(
            prev_hash=stored_prev,
            txn_id=txn_id,
            decision=decision,
            risk_score=float(score),
            timestamp_str=ts_str
        )

        if expected_hash != recorded_hash:
            tampered_records.append({
                "rowid": r_rowid,
                "transaction_id": txn_id,
                "issue": "Payload tampered: stored audit_hash does not match recomputed SHA-256."
            })

        expected_prev = recorded_hash

    is_valid = len(tampered_records) == 0

    return {
        "status": "SECURE" if is_valid else "TAMPERING_DETECTED",
        "total_records_scanned": len(rows),
        "sha256_chained_records": chained_count,
        "legacy_pre_chain_records": legacy_count,
        "chain_valid": is_valid,
        "tampered_records": tampered_records
    }


# ----------------- PROMETHEUS SCRAPE ENDPOINT -----------------
@app.get("/metrics")
async def prometheus_metrics():
    """
    Exposes native Prometheus/OpenMetrics time-series telemetry for Grafana scraping.
    """
    PROM_WRITE_QUEUE_DEPTH.set(AUDIT_WRITE_QUEUE.qsize())
    cache_stats = get_cache_metrics()
    for key, val in cache_stats.items():
        if isinstance(val, (int, float)):
            PROM_CACHE_OPERATIONS.labels(metric=key).set(val)

    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


# ----------------- ON-DEMAND PARQUET EXPORT (MEMORY-SAFE) -----------------
@app.get("/audit/export/parquet")
async def export_audit_ledger_to_parquet():
    """
    Generates and streams a compressed Apache Parquet file of recent audit logs
    directly as an attachment, capped to protect laptop RAM.
    """
    if not os.path.exists(DB_PATH):
        raise HTTPException(status_code=404, detail="Audit ledger database not found.")

    try:
        conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
        query = "SELECT rowid, * FROM fraud_audit_records ORDER BY rowid DESC LIMIT 5000"
        df = pd.read_sql_query(query, conn)
        conn.close()

        if df.empty:
            raise HTTPException(status_code=404, detail="No audit records available to export.")

        if "timestamp" in df.columns:
            df["timestamp"] = pd.to_datetime(df["timestamp"])

        buffer = io.BytesIO()
        df.to_parquet(
            buffer,
            engine="pyarrow",
            compression="snappy",
            index=False
        )
        buffer.seek(0)

        timestamp_str = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        filename = f"fraud_audit_ledger_{timestamp_str}.parquet"

        return StreamingResponse(
            buffer,
            media_type="application/octet-stream",
            headers={
                "Content-Disposition": f"attachment; filename={filename}"
            }
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Parquet export failed: {str(e)}")
    