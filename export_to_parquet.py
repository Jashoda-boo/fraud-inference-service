import os
import sqlite3
from datetime import datetime
import pandas as pd

# Configurations
DB_PATH = os.getenv("DB_PATH", "./fraud_ledger.db")
OUTPUT_DIR = os.getenv("PARQUET_EXPORT_DIR", "./analytics_exports")
COMPRESSION = "snappy"  # Options: 'snappy', 'zstd', 'gzip'

def export_audit_ledger():
    if not os.path.exists(DB_PATH):
        print(f"❌ Error: Database not found at '{DB_PATH}'")
        return

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    print("=" * 65)
    print("📦 STARTING SQLITE TO PARQUET AUDIT LEDGER EXPORT")
    print("=" * 65)
    print(f"📂 Source DB:      {os.path.abspath(DB_PATH)}")
    print(f"📂 Destination:    {os.path.abspath(OUTPUT_DIR)}")

    # Connect read-only to avoid blocking active FastAPI writes
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)

    try:
        # Read the complete audit ledger table
        query = "SELECT * FROM fraud_audit_records ORDER BY timestamp ASC"
        df = pd.read_sql_query(query, conn)
        
        row_count = len(df)
        if row_count == 0:
            print("⚠️ Ledger is empty. No records to export.")
            return

        # Ensure timestamp column has datetime types for partition indexing
        if "timestamp" in df.columns:
            df["timestamp"] = pd.to_datetime(df["timestamp"])

        # Format output filename with timestamp
        timestamp_str = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        export_filename = f"fraud_audit_ledger_{timestamp_str}.parquet"
        export_path = os.path.join(OUTPUT_DIR, export_filename)

        # Export with columnar compression
        df.to_parquet(
            export_path,
            engine="pyarrow",
            compression=COMPRESSION,
            index=False
        )

        # Calculate file sizes for compression verification
        db_size_kb = os.path.getsize(DB_PATH) / 1024
        parquet_size_kb = os.path.getsize(export_path) / 1024

        print("\n✅ EXPORT SUCCESSFUL!")
        print(f"📊 Exported Records: {row_count:,}")
        print(f"📁 Output File:      {export_filename}")
        print(f"🗜️  Parquet Size:     {parquet_size_kb:.2f} KB (Compression: {COMPRESSION})")
        print(f"💾 Original DB Size: {db_size_kb:.2f} KB")
        print("=" * 65)

    except Exception as e:
        print(f"❌ Export failed: {str(e)}")
    finally:
        conn.close()

if __name__ == "__main__":
    export_audit_ledger()