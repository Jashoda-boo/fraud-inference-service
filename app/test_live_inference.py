import sys
import requests

API_URL = "http://192.168.0.188:8000/predict"

payload = {
    "user_id": "USER_777",
    "amount": 4500.00,
    "location": "High-Risk International Zone"
}

print(f"📡 Dispatching high-risk payload to running API gateway...")

try:
    response = requests.post(API_URL, json=payload, timeout=120.0)
    print(f"📥 API Response Code: {response.status_code}")
    print(f"📊 Response Data: {response.json()}")
except requests.exceptions.ConnectionError:
    print("\n❌ Error: Connection Refused!")
    print("💡 The container crashed during initialization or your local port 8000 bridge is down.")
    print("👉 Action: Run 'docker compose logs api-service' to view the internal Python error traceback.")
except Exception as e:
    print(f"\n❌ Unexpected communication fault: {str(e)}")