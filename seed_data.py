import random
import sqlite3

conn = sqlite3.connect("fraud_detection.db")
cursor = conn.cursor()

print("🧪 Seeding database with dummy stress test logs...")

# Seed 100 API latency logs
for _ in range(100):
    status = random.choices([200, 400, 500], weights=[90, 7, 3])[0]
    latency = (
        random.uniform(0.01, 0.25)
        if status == 200
        else random.uniform(1.5, 3.0)
    )
    err = "Internal Server Error" if status == 500 else None

    cursor.execute(
        "INSERT INTO api_performance_logs (endpoint, status_code, latency_seconds, error_message) VALUES (?, ?, ?, ?)",
        ("/v1/transactions", status, latency, err),
    )

# Seed 100 Transaction evaluation logs
for i in range(100):
    status = random.choices(
        ["APPROVED", "FLAGGED", "REJECTED"], weights=[80, 15, 5]
    )[0]
    amount = random.uniform(10.0, 5000.0)

    cursor.execute(
        "INSERT INTO transactions (transaction_id, user_id, amount, status) VALUES (?, ?, ?, ?)",
        (f"TXN_{1000+i}", f"USER_{random.randint(1,20)}", amount, status),
    )

conn.commit()
conn.close()
print("🎉 Seeding complete!")