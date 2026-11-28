import asyncio
import statistics
import sys
import time
import httpx

BASE_URL = "http://127.0.0.1:8000"
CONCURRENT_BURST_SIZE = 30
P95_SLA_MS = 250.0


async def run_verification_suite():
    print("=" * 68)
    print("🛡️  MULTI-AGENT FRAUD ENGINE — ENTERPRISE SLA & INTEGRITY SUITE (v1.6.0)")
    print("=" * 68)

    async with httpx.AsyncClient(base_url=BASE_URL, timeout=15.0) as client:
        # ------------------------------------------------------------------
        # TEST 1: Functional Consensus & Cryptographic Digest Check
        # ------------------------------------------------------------------
        print("\n[1/5] Testing Tri-Agent Consensus & SHA-256 Digest Generation...")
        legit_resp = await client.post(
            "/predict",
            json={"user_id": "sla_legit_user", "amount": 250.0, "location": "Mumbai, India"}
        )
        assert legit_resp.status_code == 200, f"Expected 200, got {legit_resp.status_code}"
        legit_data = legit_resp.json()
        assert legit_data["status"] == "APPROVED", f"Expected APPROVED, got {legit_data['status']}"
        assert len(legit_data["audit_hash"]) == 64, "Invalid SHA-256 audit_hash length"

        fraud_resp = await client.post(
            "/predict",
            json={"user_id": "sla_fraud_user", "amount": 9800.0, "location": "Unknown Proxy"}
        )
        assert fraud_resp.status_code == 200, f"Expected 200, got {fraud_resp.status_code}"
        fraud_data = fraud_resp.json()
        assert len(fraud_data["audit_hash"]) == 64, "Invalid SHA-256 audit_hash length"
        assert fraud_data["previous_hash"] == legit_data["audit_hash"], "Sequential hash link broken!"
        print(f"   ✅ PASS | Legit TXN: {legit_data['transaction_id']} ({legit_data['status']})")
        print(f"   ✅ PASS | High-Risk TXN: {fraud_data['transaction_id']} ({fraud_data['status']}) -> Chained cleanly")

        # ------------------------------------------------------------------
        # TEST 2: High-Concurrency Burst & p95 Latency SLA (Cached Hot Path)
        # ------------------------------------------------------------------
        print(f"\n[2/5] Firing {CONCURRENT_BURST_SIZE} Concurrent Requests to Validate p95 SLA (< {P95_SLA_MS}ms)...")
        latencies_ms = []

        async def fire_single(idx: int):
            t0 = time.perf_counter()
            r = await client.post(
                "/predict",
                json={"user_id": "sla_legit_user", "amount": 250.0, "location": "Mumbai, India"}
            )
            elapsed = (time.perf_counter() - t0) * 1000.0
            assert r.status_code == 200, f"Burst request {idx} failed with {r.status_code}"
            latencies_ms.append(elapsed)
            return r.json()

        burst_start = time.perf_counter()
        burst_results = await asyncio.gather(*(fire_single(i) for i in range(CONCURRENT_BURST_SIZE)))
        total_burst_sec = time.perf_counter() - burst_start

        p50 = statistics.median(latencies_ms)
        sorted_lat = sorted(latencies_ms)
        p95 = sorted_lat[int(len(sorted_lat) * 0.95) - 1]
        p99 = sorted_lat[-1]
        rps = round(CONCURRENT_BURST_SIZE / total_burst_sec, 1)

        print(f"   📊 Throughput: {rps} req/sec | p50: {p50:.2f}ms | p95: {p95:.2f}ms | Max: {p99:.2f}ms")
        assert p95 <= P95_SLA_MS, f"SLA BREACH: p95 latency {p95:.2f}ms exceeded {P95_SLA_MS}ms!"
        print(f"   ✅ PASS | p95 Latency ({p95:.2f}ms) strictly within {P95_SLA_MS}ms SLA")

        # ------------------------------------------------------------------
        # TEST 3: Asynchronous Micro-Batch Write Buffer Drain
        # ------------------------------------------------------------------
        print("\n[3/5] Waiting 1.2s for Micro-Batch Write Buffer Flush & Verifying Queue Drain...")
        await asyncio.sleep(1.2)
        summary_resp = await client.get("/audit/summary")
        assert summary_resp.status_code == 200
        summary = summary_resp.json()
        buf = summary["write_buffer_telemetry"]
        cache = summary["cache_telemetry"]

        assert buf["pending_in_queue"] == 0, f"Write queue did not drain! Pending: {buf['pending_in_queue']}"
        assert buf["flushed_total"] >= CONCURRENT_BURST_SIZE + 2, "Missing flushed records in telemetry"
        print(
            f"   ✅ PASS | Flushed: {buf['flushed_total']} records across "
            f"{buf['batches_committed']} atomic batch commits | Queue Depth: {buf['pending_in_queue']}"
        )
        print(f"   ✅ PASS | LRU Cache Hit Rate: {cache.get('hit_rate_pct', 0)}%")

        # ------------------------------------------------------------------
        # TEST 4: Full-Ledger SHA-256 Chain Audit & Deterministic Replay
        # ------------------------------------------------------------------
        print("\n[4/5] Auditing Full Cryptographic SHA-256 Ledger Chain & Deterministic Replay...")
        chain_resp = await client.get("/audit/verify-chain")
        assert chain_resp.status_code == 200
        chain_data = chain_resp.json()

        assert chain_data["chain_valid"] is True, f"TAMPERING DETECTED: {chain_data['tampered_records']}"
        assert chain_data["status"] == "SECURE"

        sample_txn_id = burst_results[-1]["transaction_id"]
        replay_resp = await client.get(f"/audit/replay/{sample_txn_id}")
        assert replay_resp.status_code == 200
        replay_data = replay_resp.json()
        assert replay_data["verification_status"] == "VERIFIED", f"Replay failed for {sample_txn_id}"
        assert replay_data["cryptographic_proof"]["hash_valid"] is True

        print(
            f"   ✅ PASS | Ledger Status: {chain_data['status']} "
            f"({chain_data['sha256_chained_records']} chained records verified, 0 tampered)"
        )
        print(f"   ✅ PASS | Deterministic Replay Verified for {sample_txn_id}")

        # ------------------------------------------------------------------
        # TEST 5: Prometheus /metrics OpenMetrics Exposition Check
        # ------------------------------------------------------------------
        print("\n[5/5] Verifying Prometheus /metrics Scrape Endpoint...")
        metrics_resp = await client.get("/metrics")
        assert metrics_resp.status_code == 200
        metrics_text = metrics_resp.text

        required_metrics = [
            "fraud_inference_requests_total",
            "fraud_inference_latency_seconds_bucket",
            "fraud_composite_risk_score_bucket",
            "fraud_audit_write_queue_depth",
            "fraud_audit_batch_commits_total",
            "fraud_lru_cache_entries"
        ]
        for metric_name in required_metrics:
            assert metric_name in metrics_text, f"Missing Prometheus metric: {metric_name}"

        print("   ✅ PASS | All 6 Prometheus metric families active and scraping cleanly")

    print("\n" + "=" * 68)
    print("🏆 ALL 5 ENTERPRISE VERIFICATION GATES PASSED — ENGINE v1.6.0 READY")
    print("=" * 68)


if __name__ == "__main__":
    try:
        asyncio.run(run_verification_suite())
    except AssertionError as ae:
        print(f"\n❌ VERIFICATION FAILED: {ae}")
        sys.exit(1)
    except httpx.ConnectError:
        print(f"\n❌ CONNECTION ERROR: Could not reach {BASE_URL}. Ensure Uvicorn is running.")
        sys.exit(1)