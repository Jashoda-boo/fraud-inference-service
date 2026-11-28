import re
import json
from typing import Literal
from pydantic import BaseModel, Field
from langchain_core.messages import SystemMessage, AIMessage
from langgraph.checkpoint.base import RunnableConfig
from .state import FraudSystemState

# ... RouteDecision class remains the same ...

def supervisor_node(state: FraudSystemState, config: RunnableConfig):
    """
    Deterministic Orchestrator: Bypasses LLM instabilities for core routing.
    Directly checks state metrics using Python to eliminate infinite loops.
    """
    extracted_data = state.get("extracted_data", {})
    print(f"DEBUG - Current Extracted Data Matrix: {extracted_data}")

    # 1. If user history is missing, we must investigate
    if "user_history" not in extracted_data:
        print("➡️ Routing Protocol Decision: Investigator")
        next_worker = "Investigator"
        
    # 2. If user history is found but risk score is missing, we calculate risk
    elif "risk_score" not in extracted_data:
        print("➡️ Routing Protocol Decision: Scorer")
        next_worker = "Scorer"
        
    # 3. If risk score is found but compliance hash is missing, we audit
    elif "compliance_hash" not in extracted_data:
        print("➡️ Routing Protocol Decision: Auditor")
        next_worker = "Auditor"
        
    # 4. Everything is compiled! Finish the loop
    else:
        print("➡️ Routing Protocol Decision: FINISH")
        next_worker = "FINISH"
        
    return {"next_worker": next_worker}
# ... investigator_node, scorer_node, and auditor_node remain exactly the same ...
def investigator_node(state: FraudSystemState):
    print("🕵️ [Investigator Node] Executing query across transactional database profiles...")
    profile_metrics = {
        "user_history": {
            "account_age_days": 420,
            "past_10_min_transactions": 4,
            "velocity_threshold_exceeded": True
        }
    }
    log_entry = AIMessage(
        content="[Investigator Sync Success]: Pulled account history log metrics. Velocity threshold mismatch flagged.",
        name="Investigator"
    )
    return {"messages": [log_entry], "extracted_data": profile_metrics}

def scorer_node(state: FraudSystemState):
    print("📊 [Scorer Node] Running risk calculation algorithms...")
    metrics = state.get("extracted_data", {}).get("user_history", {})
    tx_count = metrics.get("past_10_min_transactions", 0)
    base_score = 0.2
    if metrics.get("velocity_threshold_exceeded"):
        base_score += 0.6
    calculated_score = min(base_score + (tx_count * 0.05), 1.0)
    
    log_entry = AIMessage(
        content=f"[Scorer Sync Success]: Risk coefficient calculated at {calculated_score}.",
        name="Scorer"
    )
    updated_data = dict(state.get("extracted_data", {}))
    updated_data["risk_score"] = calculated_score
    return {"messages": [log_entry], "extracted_data": updated_data}

def auditor_node(state: FraudSystemState):
    print("📜 [Auditor Node] Compiling final compliance audit trail...")
    score = state.get("extracted_data", {}).get("risk_score", 0.0)
    action_recommended = "BLOCK_TRANSACTION" if score > 0.7 else "APPROVE_TRANSACTION"
    log_entry = AIMessage(
        content=f"[Auditor Sync Success]: Compliance audit complete. Recommendation: {action_recommended}.",
        name="Auditor"
    )
    updated_data = dict(state.get("extracted_data", {}))
    updated_data["compliance_hash"] = "SHA256-8F3C91A"
    updated_data["action"] = action_recommended
    return {"messages": [log_entry], "extracted_data": updated_data}