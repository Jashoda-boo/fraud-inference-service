# app/graph/pipeline.py
from langgraph.graph import StateGraph, START, END
from .state import FraudSystemState
from .nodes import supervisor_node, investigator_node, scorer_node, auditor_node

# 1. Initialize the State Graph layout with our shared schema
workflow = StateGraph(FraudSystemState)

# 2. Add our structural worker and controller nodes cleanly
workflow.add_node("Supervisor", supervisor_node)
workflow.add_node("Investigator", investigator_node)
workflow.add_node("Scorer", scorer_node)
workflow.add_node("Auditor", auditor_node)

# 3. Establish the operational route logic entries
workflow.add_edge(START, "Supervisor")
workflow.add_edge("Investigator", "Supervisor")
workflow.add_edge("Scorer", "Supervisor")
workflow.add_edge("Auditor", "Supervisor")

# 4. Map the Supervisor conditional decisions
workflow.add_conditional_edges(
    "Supervisor",
    lambda state: state["next_worker"],
    {
        "Investigator": "Investigator",
        "Scorer": "Scorer",
        "Auditor": "Auditor",
        "FINISH": END
    }
)

compiled_graph = workflow.compile()