import os
import sqlite3

# Define the database file name
DB_NAME = "fraud_detection.db"


def setup_database():
    # This automatically creates the file if it doesn't exist and connects to it
    connection = sqlite3.connect(DB_NAME)

    # The cursor allows us to execute SQL statements
    cursor = connection.cursor()

    print("🛠️ Creating tables...")

    # Table 1: API Performance Tracking
    cursor.execute(
        """
    CREATE TABLE IF NOT EXISTS api_performance_logs (
        log_id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
        endpoint TEXT NOT NULL,
        status_code INTEGER NOT NULL,
        latency_seconds REAL NOT NULL,
        error_message TEXT DEFAULT NULL
    );
    """
    )

    # Table 2: Simulated Core Transactions (for the fraud ratios)
    cursor.execute(
        """
    CREATE TABLE IF NOT EXISTS transactions (
        transaction_id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL,
        amount REAL NOT NULL,
        status TEXT NOT NULL, -- APPROVED, FLAGGED, REJECTED
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    );
    """
    )

    # Commit saves the changes to the file
    connection.commit()
    connection.close()

    print(f"✅ Success! Database created at: {os.path.abspath(DB_NAME)}")


if __name__ == "__main__":
    setup_database()