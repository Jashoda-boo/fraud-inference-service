import asyncio
import time
import httpx

API_URL = "http://127.0.0.1:8000/predict"

async def send_transaction(client: httpx.AsyncClient, idx: int, user_id: str, amount: float, location: str):
    payload = {
        "user_id": user_id,
        "amount": amount,
        "location": location
    }
    start = time.perf_counter()
    try:
        response = await client.post(API_URL, json=payload, timeout=60.0)
        elapsed = round(time.perf_counter() - start, 2)
        if response.status_code == 200:
            data = response.json()
            status = data.get("status")
            score = data.get("fraud_probability")
            v_info = data.get("agent_breakdown", {}).get("velocity", {})
            v_count = v_info.get("count", "?")
            v_flag = v_info.get("flag", False)
            print(f"[{idx:02d}] ⏱️ {elapsed}s | {status:<8} | Risk: {score:.2f} | Velocity: #{v_count} (Flagged: {v_flag})")
            return data
        else:
            print(f"[{idx:02d}] ❌ HTTP {response.status_code}: {response.text}")
    except Exception as e:
        print(f"[{idx:02d}] ⚠️ Connection Error: {str(e)}")

async def run_burst_test():
    print("=" * 70)
    print("🚀 LAUNCHING MULTI-AGENT FRAUD INFERENCE STRESS TEST")
    print("=" * 70)
    
    target_user = "user_burst_bot_99"
    safe_amount = 75.00
    safe_location = "Mumbai, India"

    print(f"Firing 6 rapid sequential transactions for '{target_user}' to trip velocity...\n")
    
    async with httpx.AsyncClient() as client:
        for i in range(1, 7):
            await send_transaction(client, i, target_user, safe_amount, safe_location)
            await asyncio.sleep(0.3)  # Short burst delay

    print("\n" + "=" * 70)
    print("✅ Burst test complete. Check your Streamlit dashboard for updated metrics!")
    print("=" * 70)

if __name__ == "__main__":
    asyncio.run(run_burst_test())