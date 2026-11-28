import os
from datetime import datetime
from sqlalchemy import Column, String, Float, JSON, DateTime
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker

# ⚡ DYNAMIC PATHING: Safely maps into the shared container storage drive
DB_FILE = os.getenv("DB_PATH", "./fraud_ledger.db")
DATABASE_URL = f"sqlite+aiosqlite:///{DB_FILE}"

engine = create_async_engine(DATABASE_URL, echo=False)

AsyncSessionLocal = sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False
)

Base = declarative_base()

class FraudAuditRecord(Base):
    """
    SQLAlchemy model defining our permanent, tamper-evident transaction audit ledger.
    """
    __tablename__ = "fraud_audit_records"
    
    transaction_id = Column(String, primary_key=True, index=True)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)
    decision = Column(String, nullable=False)
    risk_score = Column(Float, nullable=False)
    previous_hash = Column(String(64), nullable=True)  # Cryptographic pointer to parent record
    audit_hash = Column(String(64), nullable=False, index=True)  # SHA-256 chain digest
    telemetry_dump = Column(JSON, nullable=False)

async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)