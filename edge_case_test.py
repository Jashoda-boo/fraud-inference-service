import time
import httpx

API_URL = "http://127.0.0.1:8000/predict"


def test_edge_cases():
    scenarios = {
        "1. Missing Required Field (No Amount)": {
            "transaction_id": "ERR_TXN_001",
            "user_id": "USER_999",
            "location": "Mumbai",
            "merchant_category": "entertainment",  # Added missing field
        },
        "2. Bad Data Type (String instead of Float)": {
            "transaction_id": "ERR_TXN_002",
            "user_id": "USER_999",
            "amount": "five hundred rupees",
            "location": "Mumbai",
            "merchant_category": "entertainment",
        },
        "3. Out-of-Bounds Value (Negative Amount)": {
            "transaction_id": "ERR_TXN_003",
            "user_id": "USER_999",
            "amount": -500.00,
            "location": "Mumbai",
            "merchant_category": "entertainment",
        },
        "4. Extremely Massive String (Buffer Check)": {
            "transaction_id": "ERR_TXN_004",
            "user_id": "USER_999",
            "amount": 100.00,
            "location": "A" * 5000,
            "merchant_category": "entertainment",
        },
    }

    print("⚠️ Starting Edge-Case Validation Test...")

    with httpx.Client() as client:
        for name, payload in scenarios.items():
            print(f"\nEvaluating: {name}")
            try:
                start_time = time.time()
                response = client.post(API_URL, json=payload, timeout=5.0)
                latency = time.time() - start_time

                print(f"  -> Status Code: {response.status_code}")
                print(f"  -> Latency:     {latency:.4f}s")

                # Updated to accept 422 (FastAPI standard) or 400 as a clean block
                if response.status_code in [400, 422]:
                    print(
                        "  ✅ PASS: API cleanly caught and blocked the bad input."
                    )
                elif response.status_code == 500:
                    print(
                        "  ❌ FAIL: System crashed! Check server logs for unhandled exceptions."
                    )
                else:
                    print(
                        f"  ❓ UNEXPECTED: Server returned status {response.status_code}"
                    )

            except Exception as e:
                print(f"  ❌ Connection Error: Could not reach API. ({e})")


if __name__ == "__main__":
    test_edge_cases()