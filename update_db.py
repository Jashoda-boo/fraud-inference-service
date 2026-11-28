import sqlite3

DB_PATH = "fraud_detection.db"

def patch_database():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    print("🛠️ Checking database schema columns...")
    try:
        # Add fraud_probability column if it doesn't exist
        cursor.execute("ALTER TABLE transactions ADD COLUMN fraud_probability REAL;")
        print("✅ Added 'fraud_probability' column successfully!")
    except sqlite3.OperationalError:
        print("ℹ️ 'fraud_probability' column already exists.")

    try:
        # Add status column if it doesn't exist
        cursor.execute("ALTER TABLE transactions ADD COLUMN status TEXT;")
        print("✅ Added 'status' column successfully!")
    except sqlite3.OperationalError:
        print("ℹ️ 'status' column already exists.")
        
    conn.commit()
    conn.close()
    print("🏁 Database patch complete.")

if __name__ == "__main__":
    patch_database()