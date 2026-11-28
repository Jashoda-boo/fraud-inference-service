import sqlite3
import pandas as pd

DB_PATH = "fraud_detection.db"

# Open a secure connection to your SQLite ledger file
conn = sqlite3.connect(DB_PATH)

print("📋 Querying entire transaction ledger profile...")
# Use pandas to pull the complete table array into a clean layout grid
df = pd.read_sql_query("SELECT * FROM transactions ORDER BY ROWID DESC", conn)

# Display the top 20 lines cleanly in your terminal shell
print(df.head(20))

print(f"\n✨ Printed top 20 rows out of {len(df)} total database logs.")
conn.close()