# run_simulation.py
import asyncio
from langchain_core.messages import HumanMessage
from langchain_ollama import ChatOllama  # <-- Using the local Ollama integration library
from app.graph.pipeline import compiled_graph

async def execute_local_run():
    print("🚀 Initializing 100% Free Local Multi-Agent Supervisor Engine (via Ollama)...\n")
    
    # 1. Initialize your local, completely free llama instance model
    local_llm = ChatOllama(model="qwen2.5:0.5b", temperature=0.0)
    
    # 2. Setup the initial state payload ingestion layer
    initial_state = {
        "messages": [HumanMessage(content="Process transaction reference event tx-99321. Amount: INR 145,000. Flag: High value execution.")],
        "extracted_data": {}
    }
    
    # 3. Stream dependencies into the active pipeline configuration context framework
    runtime_config = {
        "configurable": {
            "llm": local_llm
        },
        "recursion_limit": 15 # Safety limit to catch structural agent loops
    }
    
    # 4. Stream the live processing trace logs step-by-step
    try:
        async for event in compiled_graph.astream(initial_state, runtime_config):
            for node_name, state_update in event.items():
                print(f"✨ Node '{node_name}' successfully executed.")
                if "next_worker" in state_update:
                    print(f"   ↳ Supervisor Routing Decision: Next -> {state_update['next_worker']}")
                if "extracted_data" in state_update:
                    print(f"   📊 Telemetry State Sync Matrix: {state_update['extracted_data']}")
                print("-" * 60)
    except Exception as e:
        print(f"❌ Execution Error: {e}")

if __name__ == "__main__":
    asyncio.run(execute_local_run())