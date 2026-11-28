import asyncio
import time
import httpx

# Configuration
API_URL = "http://127.0.0.1:8000/v1/transactions"  # Replace with your actual endpoint
TOTAL_REQUESTS = 120
CONCURRENT_REQUESTS = 100  # Number of requests to fire simultaneously


async def send_transaction(client: httpx.AsyncClient, request_id: int):
    # Sample mock transaction payload
    payload = {
        "transaction_id": f"TXN_{int(time.time())}_{request_id}",
        "user_id": f"USER_{request_id % 10}",
        "amount": 1500.50 if request_id % 5 == 0 else 25.00,  # Mix in some high values
        "location": "Mumbai",
        "device_id": f"DEV_{request_id}",
    }

    start_time = time.time()
    try:
        response = await client.post(API_URL, json=payload, timeout=10.0)
        latency = time.time() - start_time
        return response.status_code, latency
    except Exception as e:
        latency = time.time() - start_time
        return "ERROR", latency


async def main():
    print(
        f"🚀 Starting stress test: Sending {TOTAL_REQUESTS} total requests..."
    )
    print(f"🔥 Target Concurrency: {CONCURRENT_REQUESTS} simultaneous hits.")

    # Limits the number of concurrent connections
    limits = httpx.Limits(
        max_keepalive_connections=CONCURRENT_REQUESTS,
        max_connections=CONCURRENT_REQUESTS,
    )

    async with httpx.AsyncClient(limits=limits) as client:
        # Create a pool of tasks
        tasks = [
            send_transaction(client, i) for i in range(1, TOTAL_REQUESTS + 1)
        ]

        start_wall_time = time.time()
        # Gather all responses concurrently
        results = await asyncio.gather(*tasks)
        total_wall_time = time.time() - start_wall_time

    # Process Metrics
    status_codes = {}
    latencies = []

    for status, latency in results:
        status_codes[status] = status_codes.get(status, 0) + 1
        latencies.append(latency)

    avg_latency = sum(latencies) / len(latencies) if latencies else 0

    print("\n" + "=" * 40)
    print("📊 STRESS TEST RESULTS")
    print("=" * 40)
    print(f"Total Time Taken:     {total_wall_time:.2f} seconds")
    print(f"Average Latency:      {avg_latency:.4f} seconds")
    print(f"Max Latency:          {max(latencies):.4f} seconds")
    print(f"Min Latency:          {min(latencies):.4f} seconds")
    print("\nResponse Status Breakdown:")
    for code, count in status_codes.items():
        print(f"  - Status {code}: {count} requests")
    print("=" * 40)


if __name__ == "__main__":
    asyncio.run(main())