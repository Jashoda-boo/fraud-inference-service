import json
from app.telemetry import TelemetryCollector

# Instantiate the dashboard data collection engine
collector = TelemetryCollector()

print("🔌 Sampling live database metrics via TelemetryCollector...")
metrics_snapshot = collector.get_live_metrics()

# Print the resulting dictionary cleanly formatted as JSON string
print("\n📦 Structured Telemetry Payload Snapshot:")
print(json.dumps(metrics_snapshot, indent=2))