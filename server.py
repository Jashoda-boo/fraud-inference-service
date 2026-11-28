import os
import json
from fastapi import FastAPI, HTTPException, Depends
from pydantic import BaseModel
from langchain_core.messages import HumanMessage
from langchain_ollama import ChatOllama
from app.graph.pipeline import compiled_graph

from database import init_db, AsyncSessionLocal, FraudAuditRecord

app = FastAPI(
    title="Real-Time Hierarchical Fraud Inference Service",
    description="Multi-Agent state machine engine with real-time telemetry",
    version="1.2.0"
)

class TransactionPayload(BaseModel):
    transaction_id: str
    amount: float
    currency: str = "INR"
    location: str
    flag: str = "Standard Ingestion"

# Modified to check for an environment variable, falling back to host loopback for Windows Docker
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")

local_llm = ChatOllama(
    base_url=OLLAMA_BASE_URL,
    model="llama3.2:1b",          # Target the fast 1.3GB model present on your host
    temperature=0.0,
    timeout=45.0                  # Bumped to 45s to allow for local CPU execution buffer
)
async def get_db():
    async with AsyncSessionLocal() as session:
        yield session

@app.on_event("startup")
async def on_startup():
    print("📦 Initializing Relational State Tables...")
    await init_db()

@app.post("/predict")
async def evaluate_transaction(payload: TransactionPayload, db=Depends(get_db)):
    print(f"\n⚡ Ingesting Web Request Event: {payload.transaction_id}")
    initial_state = {
        "messages": [HumanMessage(content=f"Process transaction reference event {payload.transaction_id}. Amount: {payload.currency} {payload.amount}. Location: {payload.location}.")],
        "extracted_data": {}
    }
    runtime_config = {"configurable": {"llm": local_llm}, "recursion_limit": 15}
    
    try:
        final_state = await compiled_graph.ainvoke(initial_state, runtime_config)
        telemetry = final_state.get("extracted_data", {})
        
        audit_record = FraudAuditRecord(
            transaction_id=payload.transaction_id,
            decision=telemetry.get("action", "REVIEW_REQUIRED"),
            risk_score=telemetry.get("risk_score", 0.0),
            audit_hash=telemetry.get("compliance_hash", "N/A"),
            telemetry_dump=telemetry
        )
        db.add(audit_record)
        await db.commit()
        
        return {
            "transaction_id": payload.transaction_id,
            "status": "PROCESSED_AND_STORED",
            "decision": audit_record.decision,
            "risk_score": audit_record.risk_score,
            "audit_hash": audit_record.audit_hash
        }
    except Exception as e:
        print(f"❌ Server Pipeline Error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/health")
async def health_check():
    return {"status": "healthy"}