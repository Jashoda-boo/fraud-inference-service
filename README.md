# Real-Time Fraud Inference Service with Agentic AI Mesh

A high-performance, containerized FastAPI microservice designed to evaluate real-time financial transactions for fraud risk. The system combines traditional threshold-based machine learning inference with a stateful **LangGraph Multi-Agent Workflow** to trigger autonomous forensic investigations when high-risk anomalies are detected.

---

## 🏗️ System Architecture

The application decouples instant inference execution from deep forensic verification using a deferred asynchronous handoff mechanism:

1. **Inference Layer (FastAPI):** Ingests incoming transaction payloads and runs high-speed inference contracts.
2. **Orchestration Mesh (LangGraph):** If a transaction is flagged, a stateful graph initiates a three-node agent crew.
3. **Data Tooling (Databricks SDK):** A specialized worker agent queries live gold behavioral tables via the Databricks REST client.
4. **Cognitive Reasoning (LangChain + GPT-4o):** A risk-scoring agent utilizes LLM semantic reasoning to evaluate anomalies.
5. **DevOps Packaging (Docker):** The entire framework is containerized for cloud-agnostic deployment.

---

## 🛠️ Tech Stack

* **Frameworks:** FastAPI, Pydantic, Pydantic-Settings
* **Agentic AI:** LangGraph, LangChain Core
* **Data & MLOps:** Databricks SDK, MLflow Model Registry
* **Infrastructure:** Docker, Linux (Alpine/Slim base environments)

---

## 🚀 Getting Started

### Prerequisites
* Docker Desktop installed and active
* Databricks Workspace workspace access tokens

### Quick Start (Containerized Deployment)

1. Clone the repository and navigate to the project root:
   ```bash
   git clone [https://github.com/your-username/fraud-inference-service.git](https://github.com/your-username/fraud-inference-service.git)
   cd fraud-inference-service