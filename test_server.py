# test_server.py
import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker

from server import app, get_db
from database import Base, FraudAuditRecord

# 1. Setup an isolated, temporary in-memory database URL for pristine test isolation
TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"
test_engine = create_async_engine(TEST_DATABASE_URL, echo=False)
TestAsyncSessionLocal = sessionmaker(
    bind=test_engine,
    class_=AsyncSession,
    expire_on_commit=False
)

@pytest_asyncio.fixture(scope="function", autouse=True)
async def setup_test_db():
    """Builds clean temporary relational database structures before every single test run."""
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)

async def override_get_db():
    """Overrides the production database connection dependency injector."""
    async with TestAsyncSessionLocal() as session:
        yield session

# Apply the dependency override to our FastAPI app instance
app.dependency_overrides[get_db] = override_get_db

@pytest.mark.asyncio
async def test_evaluate_transaction_flow():
    """
    Integration Test Case: Verifies that an incoming payload triggers successful 
    graph execution, state updates, and relational persistence tracking.
    """
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        
        # Ingest a clean, test-bound transaction structure
        test_payload = {
            "transaction_id": "tx-test-7700",
            "amount": 50000.0,
            "currency": "INR",
            "location": "Local Host Test Gateway"
        }
        
        response = await ac.post("/api/v1/evaluate", json=test_payload)
        
        # --- ASSERTION SWEEPS ---
        assert response.status_code == 200
        data = response.json()
        
        # Verify response matches our data schemas precisely
        assert data["transaction_id"] == "tx-test-7700"
        assert data["status"] == "PROCESSED_AND_STORED"
        assert data["decision"] in ["BLOCK_TRANSACTION", "APPROVE_TRANSACTION", "REVIEW_REQUIRED"]
        assert "risk_score" in data
        assert "audit_hash" in data
        
        print("\n✅ API Response Structural Verification Passed.")

@pytest.mark.asyncio
async def test_database_ledger_persistence():
    """
    Relational Ledger Assert Test: Verifies that the graph's final metadata payload
    is actively written to our schema tables instead of just running in memory.
    """
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        unique_id = "tx-db-verify-99"
        test_payload = {
            "transaction_id": unique_id,
            "amount": 12000.0,
            "location": "Secure Validation Node"
        }
        
        await ac.post("/api/v1/evaluate", json=test_payload)
        
        # Query the isolated database directly to check if the record exists
        async with TestAsyncSessionLocal() as session:
            result = await session.get(FraudAuditRecord, unique_id)
            
            assert result is not None
            assert result.transaction_id == unique_id
            assert isinstance(result.risk_score, float)
            assert result.audit_hash == "SHA256-8F3C91A"
            
            print("✅ Relational Database Persistence Verification Passed.")