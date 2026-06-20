"""
conftest.py
Shared pytest fixtures for the ScaleLens backend test suite.

Why fixtures over setUp/tearDown:
  - Fixtures compose naturally; setUp/tearDown requires inheritance hierarchies.
  - Async fixtures work seamlessly with pytest-asyncio and asyncio_mode="auto".
  - Scope='session' for the app/client means we pay the startup cost once
    per test session, not once per test function.
"""

from __future__ import annotations

import asyncio
import os

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from motor.motor_asyncio import AsyncIOMotorClient

from app.db.mongo import connect_to_mongo, close_mongo_connection
from app.db.redis_client import connect_to_redis, close_redis_connection

# ── Environment overrides (must be set before app imports) ────────────────────
# CI sets these as environment variables; for local dev they fall back to the
# defaults below so tests run without a .env file.
os.environ.setdefault("MONGO_URI", "mongodb://localhost:27017")
os.environ.setdefault("MONGO_INITDB_DATABASE", "scalelens_test")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379")

# Import AFTER env vars are set so Settings picks them up.
from app.main import app  # noqa: E402


@pytest.fixture(scope="session")
def event_loop_policy():
    """Use the default asyncio event loop policy for the test session."""
    return asyncio.DefaultEventLoopPolicy()


@pytest_asyncio.fixture(scope="session", autouse=True)
async def init_services():
    await connect_to_mongo()
    await connect_to_redis()
    yield
    await close_mongo_connection()
    await close_redis_connection()


@pytest_asyncio.fixture(scope="session")
async def client():
    """
    HTTPX AsyncClient backed by the FastAPI ASGI app.

    Why ASGITransport (not TestClient):
      TestClient is synchronous and blocks on async operations.
      ASGITransport runs the app in the same event loop as the tests,
      giving full async support including Motor/Redis awaits.

    Scope='session': the app starts up once, all tests share the same
    MongoDB and Redis connections, avoiding repeated connection overhead.
    """
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
        headers={"X-API-Key": "scalelens-secret-key"},
    ) as ac:
        yield ac


@pytest_asyncio.fixture(scope="session")
async def db():
    """Direct Motor database handle for assertions in tests."""
    settings_uri = os.environ["MONGO_URI"]
    db_name = os.environ["MONGO_INITDB_DATABASE"]
    motor_client = AsyncIOMotorClient(settings_uri)
    database = motor_client[db_name]
    yield database
    motor_client.close()


@pytest_asyncio.fixture(autouse=True)
async def clean_db(db):
    """
    Drop all test collections before each test for a clean slate.

    Why autouse=True: guarantees isolation without requiring every test
    function to call a cleanup helper manually.
    Why drop before (not after): if a test crashes midway, the next test
    still gets a clean DB.
    """
    collections = await db.list_collection_names()
    for col in collections:
        await db.drop_collection(col)
    yield
