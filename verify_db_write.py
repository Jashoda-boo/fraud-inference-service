import sqlite3
import os
from datetime import datetime

DB_PATH = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "fraud_detection.db")
)
abs_path = os.path.abspath(DB_PATH)

print(f"🔍 Attempting direct write to database at: {abs_path}")

try:
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Insert a clear, easily identifiable test transaction
    test_id = f"TXN_DIAGNOSTIC_{int(datetime.now().timestamp())}"
    
    cursor.execute("""
        INSERT INTO transactions (transaction_id, user_id, amount, fraud_probability, status)
        VALUES (?, ?, ?, ?, ?)
    """, (test_id, "USER_DIAG", 999.99, 0.05, "APPROVED"))
    
    conn.commit()
    conn.close()
    print(f"✅ Success! Transaction {test_id} written and committed directly to the database.")
    
except Exception as e:
    print(f"❌ Database write failed: {str(e)}")