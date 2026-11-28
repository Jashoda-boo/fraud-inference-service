import os
import json
import pandas as pd
import requests
import streamlit as st

st.set_page_config(page_title="Real-Time Fraud Telemetry Console", layout="wide")
st.title("🛡️ Multi-Agent Fraud Telemetry Control Center")

API_BASE_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000")

# ----------------- SIDEBAR: SIMULATOR & AGENT BREAKDOWN -----------------
st.sidebar.header("🧪 Transaction Simulator")
st.sidebar.caption("Fire test payloads through the multi-agent consensus pipeline.")

with st.sidebar.form("simulate_txn_form"):
    user_id = st.text_input("User ID", value="user_alpha_42")
    amount = st.number_input("Amount ($)", min_value=1.0, value=12500.0, step=100.0)
    location = st.text_input("Origin Location / Node", value="Tor_Exit_Node_Bucharest")
    submitted = st.form_submit_button("⚡ Run Fraud Inference")

if submitted:
    payload = {"user_id": user_id, "amount": amount, "location": location}
    try:
        with st.spinner("Executing agent consensus..."):
            res = requests.post(f"{API_BASE_URL}/predict", json=payload, timeout=90)
        
        if res.status_code == 200:
            result = res.json()
            status = result.get("status")
            score = result.get("fraud_probability", 0.0)
            
            if status == "FRAUD":
                st.sidebar.error(f"🚨 Status: {status} (Risk Score: {score})")
            else:
                st.sidebar.success(f"✅ Status: {status} (Risk Score: {score})")

            # Real-time multi-agent diagnostic panel
            agents = result.get("agent_breakdown", {})
            v_agent = agents.get("velocity", {})
            b_agent = agents.get("behavioral", {})
            g_agent = agents.get("geographic", {})

            with st.sidebar.expander("🔍 Multi-Agent Diagnostic Audit", expanded=True):
                # 1. Velocity Audit
                v_attempts = v_agent.get("count", "N/A")
                st.markdown(f"**⚡ Velocity Agent (30% wt) — Attempt #{v_attempts}:**")
                st.caption(f"Score: `{v_agent.get('score', 0.0)}` | Flagged: `{v_agent.get('flag', False)}`")
                st.caption(f"_{v_agent.get('reason', 'N/A')}_")
                
                st.divider()

                # 2. Behavioral Audit
                b_cached = "⚡ Cached" if b_agent.get("cached") else "🤖 Evaluated"
                st.markdown(f"**🧠 Behavioral Agent (40% wt) — {b_cached}:**")
                st.caption(f"Score: `{b_agent.get('score', 0.0)}` | Flagged: `{b_agent.get('flag', False)}`")
                st.caption(f"_{b_agent.get('reason', 'N/A')}_")
                
                st.divider()
                
                # 3. Geographic Audit
                g_cached = "⚡ Cached" if g_agent.get("cached") else "🤖 Evaluated"
                st.markdown(f"**🌐 Geographic Agent (30% wt) — {g_cached}:**")
                st.caption(f"Score: `{g_agent.get('score', 0.0)}` | Flagged: `{g_agent.get('flag', False)}`")
                st.caption(f"_{g_agent.get('reason', 'N/A')}_")
        else:
            st.sidebar.error(f"API Error {res.status_code}: {res.text}")
    except Exception as err:
        st.sidebar.error(f"Connection failure to FastAPI: {err}")

# ----------------- TELEMETRY VIEWER (API-DRIVEN) -----------------
def fetch_summary_metrics():
    try:
        r = requests.get(f"{API_BASE_URL}/audit/summary", timeout=5)
        return r.json() if r.status_code == 200 else {}
    except Exception:
        return {}

def fetch_ledger_records(decision=None, min_risk=0.0, limit=50):
    try:
        params = {"min_risk": min_risk, "limit": limit}
        if decision and decision != "ALL":
            params["decision"] = decision
        r = requests.get(f"{API_BASE_URL}/audit/ledger", params=params, timeout=5)
        if r.status_code == 200:
            return r.json().get("records", [])
        return []
    except Exception:
        return []

@st.fragment(run_every="4s")
def render_live_telemetry():
    summary = fetch_summary_metrics()

    if not summary or summary.get("total_monitored_operations", 0) == 0:
        st.info("📥 Waiting for data... Submit a test transaction from the sidebar to activate the console!")
        return

    # 1. Primary Pipeline Performance Metrics
    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Total Operations", summary.get("total_monitored_operations", 0))
    m2.metric("Approved Operations", summary.get("approved_operations", 0))
    m3.metric("Flagged Fraud Vectors", summary.get("flagged_fraud_vectors", 0))
    m4.metric("Average Risk Index", summary.get("average_risk_index", 0.0))
    m5.metric("Fraud Rate", f"{summary.get('fraud_rate_percentage', 0.0)}%")

    # 2. In-Memory LRU Cache Performance KPI Bar
    cache_data = summary.get("cache_telemetry", {})
    hit_rate = cache_data.get("hit_rate_pct", 0.0)
    total_hits = cache_data.get("total_hits", 0)
    total_misses = cache_data.get("total_misses", 0)
    geo_sz = cache_data.get("geo_cache", {}).get("size", 0)
    beh_sz = cache_data.get("behavior_cache", {}).get("size", 0)

    st.markdown("---")
    st.markdown("##### ⚡ Inference Acceleration & Cache Telemetry")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Cache Hit Rate", f"{hit_rate}%")
    c2.metric("Cache Hits (Sub-1ms)", total_hits)
    c3.metric("Cache Misses (Ollama)", total_misses)
    c4.metric("Active Cached Keys", f"{geo_sz + beh_sz} keys")
    st.markdown("---")

    # 3. Controls: Filters & Export
    st.subheader("📋 Core Audit Trail Ledger")
    c_filter, c_risk, c_export = st.columns([2, 2, 1])

    with c_filter:
        decision_filter = st.selectbox(
            "Filter by Status",
            options=["ALL", "FRAUD", "APPROVED"],
            index=0
        )

    with c_risk:
        min_risk_filter = st.slider("Minimum Risk Score", 0.0, 1.0, 0.0, step=0.05)

    records = fetch_ledger_records(decision=decision_filter, min_risk=min_risk_filter, limit=100)
    df = pd.DataFrame(records)

    with c_export:
        st.write("")
        st.write("")
        if not df.empty:
            csv_data = df.to_csv(index=False).encode('utf-8')
            st.download_button(
                label="📥 Export (CSV)",
                data=csv_data,
                file_name="fraud_audit_ledger.csv",
                mime="text/csv",
                use_container_width=True
            )

    # 4. Render Visual Chart & Table
    if not df.empty and 'risk_score' in df.columns:
        st.subheader("📈 Real-Time Risk Distribution")
        chart_data = df[['timestamp', 'risk_score']].head(20).copy()
        chart_data = chart_data.iloc[::-1]
        st.line_chart(chart_data.set_index('timestamp'))

        # Display Ledger
        display_cols = [c for c in ['timestamp', 'transaction_id', 'decision', 'risk_score', 'audit_hash'] if c in df.columns]
        st.dataframe(df[display_cols], use_container_width=True)

        # Expandable inspection for recent transactions
        with st.expander("🔬 Deep Telemetry Inspection (Latest Transaction)", expanded=False):
            latest_telemetry = records[0].get("telemetry_dump")
            if isinstance(latest_telemetry, str):
                try:
                    latest_telemetry = json.loads(latest_telemetry)
                except Exception:
                    pass
            st.json(latest_telemetry)
    else:
        st.warning("No records match the selected filter criteria.")

render_live_telemetry()