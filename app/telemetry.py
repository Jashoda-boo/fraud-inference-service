import sqlite3
from datetime import datetime
import os

class TelemetryCollector:
    def __init__(self, db_path: str = "fraud_detection.db"):
        # Make the path absolute so it always looks at the root folder database file
        self.db_path = os.path.abspath(db_path)

    def get_live_metrics(self) -> dict:
        """Queries SQLite and compiles a fresh system telemetry snapshot."""
        try:
            # Open a completely fresh connection explicitly on every call
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            # 1. Compute Core Volume Aggregations
            cursor.execute("SELECT COUNT(*), AVG(amount), AVG(fraud_probability) FROM transactions")
            total_txns, avg_amount, avg_fraud_prob = cursor.fetchone()

            total_txns = total_txns or 0
            avg_amount = avg_amount or 0.0
            avg_fraud_prob = avg_fraud_prob or 0.0

            # 2. Compute Operational Tier Distribution
            cursor.execute("SELECT status, COUNT(*) FROM transactions GROUP BY status")
            status_rows = cursor.fetchall()
            status_dist = {status: count for status, count in status_rows}

            # 3. Fetch Recent Transaction Feed
            cursor.execute("""
                SELECT transaction_id, user_id, amount, fraud_probability, status 
                FROM transactions 
                ORDER BY ROWID DESC 
                LIMIT 5
            """)
            recent_rows = cursor.fetchall()

            recent_transactions = []
            for row in recent_rows:
                recent_transactions.append({
                    "transaction_id": row[0],
                    "user_id": row[1],
                    "amount": row[2],
                    "fraud_probability": row[3],
                    "status": row[4]
                })

            # CRITICAL STEP: Close connection completely to release file tracking handles
            conn.close()

            return {
                "timestamp": datetime.now().strftime("%H:%M:%S"),
                "summary": {
                    "total_transactions": total_txns,
                    "average_amount": round(avg_amount, 2),
                    "mean_fraud_score": round(avg_fraud_prob, 4),
                },
                "distributions": status_dist,
                "recent_activity": recent_transactions,
            }

        except Exception as e:
            return {"error": f"Telemetry sampling failed: {str(e)}"}