import asyncio
import time
import httpx

API_URL = "http://127.0.0.1:8000/predict"


async def send_mock_transaction(client, index):
    # Dynamically alternate payloads to mimic a natural blend of high and low-risk behavior
    is_even = index % 2 == 0
    payload = {
        "transaction_id": f"TXN_STRESS_{index:03d}",
        "user_id": f"USER_{100 + index}",
        "amount": 9500.00 if not is_even else 45.50,
        "location": "New York" if not is_even else "Vasai",
        "merchant_category": "entertainment",
        "failed_attempts_30m": 4 if not is_even else 0,
        "device_id": f"DEV_ID_{index}",
    }

    try:
        start = time.time()
        response = await client.post(API_URL, json=payload, timeout=10.0)
        latency = time.time() - start
        return response.status_code, latency
    except Exception as e:
        return "ERROR", 0.0


async def main():
    print("⚡ Initiating High-Concurrency ML Pipeline Stress Test...")
    print("🚀 Dispatching 50 simultaneous transactions to your machine learning model...")

    limits = httpx.Limits(max_keepalive_connections=10, max_connections=60)
    async with httpx.AsyncClient(limits=limits) as client:
        start_time = time.time()

        # Generate 50 concurrent tasks
        tasks = [send_mock_transaction(client, i) for i in range(1, 51)]
        results = await asyncio.gather(*tasks)

        total_time = time.time() - start_time

    # Process metrics
    statuses = [r[0] for r in results]
    latencies = [r[1] for r in results if r[0] == 200]

    print("\n📊 Concurrency Performance Metrics:")
    print(f"  -> Total Processing Window:  {total_time:.4f}s")
    print(f"  -> Successful HTTP 200s:      {statuses.count(200)} / 50")
    if latencies:
        print(f"  -> Average Model Latency:    {sum(latencies)/len(latencies):.4f}s")
        print(f"  -> Peak Request Latency:     {max(latencies):.4f}s")
    print("\n🏁 Integration validation complete!")


if __name__ == "__main__":
    asyncio.run(main())