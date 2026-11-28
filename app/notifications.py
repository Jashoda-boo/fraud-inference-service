import os
import httpx
import logging

logger = logging.getLogger("fraud_notifier")

WEBHOOK_URL = os.getenv("FRAUD_ALERT_WEBHOOK_URL", "")

async def dispatch_fraud_alert(transaction_id: str, user_id: str, amount: float, location: str, risk_score: float, breakdown: dict):
    """
    Dispatches a high-priority fraud alert to Discord, Slack, or a custom webhook endpoint.
    Executes safely with strict timeouts to prevent slowing down the main inference response.
    """
    # 1. Fallback: Always print a clean security event to the console
    print(f"\n🚨 [SECURITY ALERT] High-Risk Fraud Vector Intercepted!")
    print(f"   ├─ TXN ID:     {transaction_id}")
    print(f"   ├─ User ID:    {user_id}")
    print(f"   ├─ Amount:     ${amount:,.2f}")
    print(f"   ├─ Location:   {location}")
    print(f"   ├─ Risk Score: {risk_score}")
    print(f"   └─ Consensus:  {breakdown}\n")

    # 2. Remote Webhook Dispatcher
    if not WEBHOOK_URL:
        # No webhook configured; local alert completed
        return

    # Payload structured to work cleanly with both Discord and Slack incoming webhooks
    b_agent = breakdown.get("behavioral", {})
    g_agent = breakdown.get("geographic", {})
    
    payload = {
        "content": f"🚨 **FRAUD INTERCEPTION ALERT** — Risk Index `{risk_score:.2f}`",
        "embeds": [
            {
                "title": f"Transaction Flagged: {transaction_id}",
                "color": 15158332,  # Crimson Red
                "fields": [
                    {"name": "User ID", "value": f"`{user_id}`", "inline": True},
                    {"name": "Amount", "value": f"`${amount:,.2f}`", "inline": True},
                    {"name": "Location", "value": f"`{location}`", "inline": True},
                    {
                        "name": "Behavioral Agent (60% wt)",
                        "value": f"Score: `{b_agent.get('score', 0)}`\n_{b_agent.get('reason', 'N/A')}_",
                        "inline": False
                    },
                    {
                        "name": "Geographic Agent (40% wt)",
                        "value": f"Score: `{g_agent.get('score', 0)}`\n_{g_agent.get('reason', 'N/A')}_",
                        "inline": False
                    }
                ],
                "footer": {"text": "Multi-Agent Fraud Defense Engine"}
            }
        ]
    }

    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.post(WEBHOOK_URL, json=payload)
            if resp.status_code not in (200, 204):
                logger.warning(f"Webhook delivery failed with HTTP {resp.status_code}")
    except Exception as e:
        logger.error(f"Failed to transmit fraud alert webhook: {str(e)}")