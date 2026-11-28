#!/bin/bash
set -e

echo "🚀 Starting FastAPI Fraud Engine on port 8000..."
uvicorn main:app --host 0.0.0.0 --port 8000 &

echo "🚀 Starting Streamlit Telemetry Dashboard on port 8501..."
streamlit run dashboard.py \
    --server.port 8501 \
    --server.address 0.0.0.0 \
    --server.headless true \
    --browser.gatherUsageStats false &

# Wait for any process to exit
wait -n

# Exit with status of process that exited first
exit $?