from app.features import FeatureEngine

# Instantiate the engine
engine = FeatureEngine()

# Test Payload mimicking a local transaction coming into your API
mock_payload = {
    "transaction_id": "TXN_W4_001",
    "user_id": "USER_7",
    "amount": 2500.00,
    "location": "Vasai",
    "failed_attempts_30m": 1,
}

print("⚙️ Processing mock payload through Feature Engine...")
vector = engine.preprocess_payload(mock_payload)

print("\n📊 Transformation Results:")
print(f"Raw Input:  {mock_payload}")
print(f"ML Vector:  {vector}")
print(f"Feature Blueprint Layout order: {engine.feature_names}")