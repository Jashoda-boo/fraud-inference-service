import time
import requests
import random
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor

API_URL = "http://127.0.0.1:8000/predict"
TOTAL_REQUESTS = 30
CONCURRENT_WORKERS = 5

def dispatch_mock_request(index: int) -> float:
    """Dispatches a payload and returns the round-trip execution latency."""
    payload = {
        "transaction_id": f"BENCH_{int(datetime.now().timestamp())}_{index}_{random.randint(1000, 9999)}",
        "user_id": f"USER_{random.randint(100, 999)}",
        "amount": round(random.uniform(5.0, 1000.0), 2),
        "location": "Mumbai",
        "device_type": "Mobile",
        "merchant_category": "entertainment",
        "device_id": f"DEV_{random.randint(10000, 99999)}"
    }
    
    start_time = time.perf_counter()
    try:
        response = requests.post(API_URL, json=payload, timeout=2.0)
        end_time = time.perf_counter()
        
        if response.status_code == 200:
            return end_time - start_time
        else:
            print(f"❌ Request {index} failed with status: {response.status_code}")
            return -1.0
    except Exception as e:
        print(f"🚨 Request {index} encountered connection exception: {e}")
        return -1.0

print(f"🚀 Initializing Performance Benchmark Assessment...")
print(f"📊 Dispatched Volume: {TOTAL_REQUESTS} requests | Concurrency: {CONCURRENT_WORKERS} workers\n")

start_bench = time.perf_counter()

# Execute concurrent requests using a ThreadPoolExecutor context
with ThreadPoolExecutor(max_workers=CONCURRENT_WORKERS) as executor:
    latencies = list(executor.map(dispatch_mock_request, range(TOTAL_REQUESTS)))

end_bench = time.perf_counter()

# Filter successful runs
valid_latencies = [l for l in latencies if l > 0]
success_rate = (len(valid_latencies) / TOTAL_REQUESTS) * 100

print("=" * 50)
print(f"🏁 BENCHMARK COMPLETED IN: {end_bench - start_bench:.2f} seconds")
print(f"✅ Successful Transactions: {len(valid_latencies)} / {TOTAL_REQUESTS} ({success_rate:.1f}%)")

if valid_latencies:
    avg_latency_ms = (sum(valid_latencies) / len(valid_latencies)) * 1000
    min_latency_ms = min(valid_latencies) * 1000
    max_latency_ms = max(valid_latencies) * 1000
    print(f"⚡ Average API Latency: {avg_latency_ms:.2f} ms")
    print(f"📉 Minimum Latency:     {min_latency_ms:.2f} ms")
    print(f"📈 Maximum Latency:     {max_latency_ms:.2f} ms")
print("=" * 50)