import asyncio
import os
from collections.abc import AsyncGenerator, Generator

import pytest
from fakeredis import FakeRedis
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.config import Settings
from app.core.database import Base, get_db
from app.core.redis import get_redis
from app.main import create_app

_sequences: dict[str, int] = {}


def nextval_callback(name: str) -> int:
    """Mock database sequence incrementer for SQLite."""
    if name not in _sequences:
        _sequences[name] = 100000
    _sequences[name] += 1
    return _sequences[name]


def get_test_settings() -> Settings:
    """Provide settings configured for the test environment."""
    # Use environment DATABASE_URL if present
    db_url = os.getenv("TEST_DATABASE_URL")
    if not db_url:
        # [TRACE: EDITED] Reverted back to in-memory (:memory:) SQLite to ensure single connection speed and eliminate concurrency lock failures.
        db_url = "sqlite+aiosqlite:///:memory:"
    return Settings(
        DATABASE_URL=db_url,
        REDIS_URL="redis://localhost:6379/1",
        JWT_SECRET_KEY="test-jwt-secret-key-very-secure",
        SHORTCODE_HMAC_SECRET="test-shortcode-hmac-secret-very-secure",
        BCRYPT_ROUNDS=4,  # Use low rounds to keep tests fast
        DEBUG=True,
    )


@pytest.fixture(scope="session")
def event_loop() -> Generator[asyncio.AbstractEventLoop, None, None]:
    """Create a single session-scoped event loop for async tests."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="session")
async def test_engine():
    """Create the test database engine."""
    settings = get_test_settings()
    engine = create_async_engine(settings.DATABASE_URL)

    # SQLite needs custom 'nextval' function registered on every connection
    if settings.DATABASE_URL.startswith("sqlite"):
        @event.listens_for(engine.sync_engine, "connect")
        def add_sqlite_functions(dbapi_connection, connection_record):
            dbapi_connection.create_function("nextval", 1, nextval_callback)

    yield engine
    await engine.dispose()


@pytest.fixture
async def db_session(test_engine) -> AsyncGenerator[AsyncSession, None]:
    """Provide an isolated database session with fresh tables per test function."""
    settings = get_test_settings()

    async with test_engine.begin() as conn:
        if not settings.DATABASE_URL.startswith("sqlite"):
            await conn.execute("CREATE SEQUENCE IF NOT EXISTS short_code_seq START 100000")
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(
        test_engine, class_=AsyncSession, expire_on_commit=False
    )
    async with session_factory() as session:
        yield session
        await session.rollback()

    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        if not settings.DATABASE_URL.startswith("sqlite"):
            await conn.execute("DROP SEQUENCE IF EXISTS short_code_seq")


@pytest.fixture
def fake_redis() -> Generator[FakeRedis, None, None]:
    """Provide a FakeRedis client for isolating Redis calls in tests."""
    from fakeredis.aioredis import FakeRedis as AsyncFakeRedis
    redis = AsyncFakeRedis(decode_responses=True)
    yield redis
    # Flush all keys on teardown
    # Note: AsyncFakeRedis inherits synchronous flushall from FakeRedis
    redis.flushall()


# [TRACE: ADDED] Mock classes to simulate MongoDB async collection and aggregation pipelines in-memory for integration tests.
class MockMongoCursor:
    def __init__(self, data):
        self.data = data

    async def to_list(self, length):
        return self.data


class MockMongoCollection:
    def __init__(self):
        self.documents = []

    async def create_index(self, keys, **kwargs):
        pass

    async def insert_one(self, doc):
        # Store a copy of the inserted document
        self.documents.append(doc.copy() if hasattr(doc, "copy") else doc)
        return doc

    async def count_documents(self, filter_query):
        short_code = filter_query.get("short_code")
        return sum(1 for d in self.documents if d.get("short_code") == short_code)

    async def aggregate(self, pipeline):
        # Simulate MongoDB aggregation pipelines used in ClickRepository
        short_code = pipeline[0]["$match"]["short_code"]
        matched_docs = [d for d in self.documents if d.get("short_code") == short_code]

        total_count = [{"count": len(matched_docs)}]

        referrers = {}
        countries = {}
        devices = {}
        browsers = {}
        daily_trends = {}

        from datetime import datetime
        for doc in matched_docs:
            ref = doc.get("referrer")
            referrers[ref] = referrers.get(ref, 0) + 1

            c = doc.get("country")
            countries[c] = countries.get(c, 0) + 1

            d = doc.get("device_platform")
            devices[d] = devices.get(d, 0) + 1

            b = doc.get("browser")
            browsers[b] = browsers.get(b, 0) + 1

            dt = doc.get("timestamp")
            if dt:
                if isinstance(dt, datetime):
                    dt_str = dt.strftime("%Y-%m-%d")
                else:
                    dt_str = str(dt)[:10]
                daily_trends[dt_str] = daily_trends.get(dt_str, 0) + 1

        ref_list = [{"_id": k, "count": v} for k, v in referrers.items()]
        c_list = [{"_id": k, "count": v} for k, v in countries.items()]
        dev_list = [{"_id": k, "count": v} for k, v in devices.items()]
        br_list = [{"_id": k, "count": v} for k, v in browsers.items()]
        dt_list = [{"_id": k, "count": v} for k, v in daily_trends.items()]

        facet_result = {
            "total_count": total_count,
            "referrers": ref_list,
            "countries": c_list,
            "devices": dev_list,
            "browsers": br_list,
            "daily_trends": dt_list
        }

        return MockMongoCursor([facet_result])


@pytest.fixture
async def client(
    db_session: AsyncSession, fake_redis: FakeRedis
) -> AsyncGenerator[AsyncClient, None]:
    """Provide an HTTPX async test client with dependencies overridden."""
    app = create_app()

    # Create local mock DB instance
    mock_collection = MockMongoCollection()
    class MockMongoDatabase:
        def __getitem__(self, name):
            if name == "click_logs":
                return mock_collection
            return None

    # Override dependencies back to standard single session sharing
    app.dependency_overrides[get_db] = lambda: db_session
    app.dependency_overrides[get_redis] = lambda: fake_redis

    # [TRACE: ADDED] Override get_mongo_db with in-memory database mock for tests.
    from app.core.mongo import get_mongo_db
    app.dependency_overrides[get_mongo_db] = lambda: MockMongoDatabase()

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.fixture
async def auth_headers(client: AsyncClient) -> dict[str, str]:
    """Helper fixture to register a user, log them in, and return headers with JWT."""
    user_data = {
        "email": "testuser@example.com",
        "password": "StrongPassword123!",
    }
    # Register
    await client.post("/api/auth/register", json=user_data)
    # Login
    resp = await client.post("/api/auth/login", json=user_data)
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
