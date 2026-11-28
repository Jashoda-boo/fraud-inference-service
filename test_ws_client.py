# test_ws_client.py
import asyncio
import json
import sys

# Ensure the websockets library is present
try:
    import websockets
except ImportError:
    print("Installing required client dependency...")
    import subprocess
    subprocess.check_call([sys.executable, "-m", "pip", "install", "websockets"])
    import websockets

async def connect_and_stream():
    uri = "ws://127.0.0.1:8000/api/v1/ws/evaluate"
    
    async with websockets.connect(uri) as websocket:
        # Send a heavy-risk transaction profile to the live stream
        test_payload = {
            "transaction_id": "tx-ws-9901",
            "amount": 250000.0,
            "currency": "INR",
            "location": "Remote Session Ingress"
        }
        
        print(f"📡 Sending payload for {test_payload['transaction_id']} to socket listener...")
        await websocket.send(json.dumps(test_payload))
        
        # Listen indefinitely for incoming telemetry frames
        while True:
            try:
                message = await websocket.recv()
                event_data = json.loads(message)
                print(f"\n✨ Received Live Stream Event Frame:")
                print(json.dumps(event_data, indent=4))
                
                if event_data.get("event") == "COMPLETE":
                    break
            except websockets.ConnectionClosed:
                print("🔌 Stream socket channel closed.")
                break

if __name__ == "__main__":
    asyncio.run(connect_and_stream())