import sqlite3

DB_PATH = "fraud_detection.db"


def calculate_production_telemetry():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    print("📊 Fetching Live Production Telemetry Metrics...\n")

    # 1. Total volume and average fraud probability metrics
    cursor.execute(
        """
        SELECT 
            COUNT(*), 
            AVG(amount), 
            AVG(fraud_probability) 
        FROM transactions
    """
    )
    total_txns, avg_amount, avg_fraud_prob = cursor.fetchone()

    print("--- 📈 Core Operational Volume ---")
    print(f"  Total Processed Transactions: {total_txns}")
    print(f"  Average Transaction Value:    ₹{avg_amount:.2f}")
    print(f"  Mean System Fraud Risk Score: {avg_fraud_prob:.4f}")

    # 2. Operational Action Distribution Tiers
    cursor.execute(
        """
        SELECT status, COUNT(*) 
        FROM transactions 
        GROUP BY status
    """
    )
    status_distribution = cursor.fetchall()

    print("\n--- 🛡️ Tier Action Distributions ---")
    for status, count in status_distribution:
        percentage = (count / total_txns) * 100 if total_txns > 0 else 0
        print(f"  [{status}]: {count} occurrences ({percentage:.1f}%)")

    conn.close()


if __name__ == "__main__":
    calculate_production_telemetry()