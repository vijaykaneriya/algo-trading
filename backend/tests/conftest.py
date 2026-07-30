"""
tests/conftest.py

Shared fixtures for the Step 15 (Authentication) test suite. Uses an
in-memory SQLite engine, not the project's configured PostgreSQL — no
Postgres is reachable in this sandbox (same constraint documented in
infrastructure/database/base.py's own docstring), and `Uuid`/JSON column
types are deliberately portable so this works with zero code
differences from production, exactly per that file's design intent.
"""

import asyncio

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine

from src.infrastructure.database.base import Base
from src.infrastructure.database.models import *  # noqa: F401,F403  (registers every model on Base.metadata)


@pytest.fixture(scope="session")
def event_loop():
    """One event loop for the whole test session — matches pytest-asyncio's own recommended pattern for session-scoped async fixtures."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture
async def engine() -> AsyncEngine:
    """A fresh in-memory SQLite database per test — total isolation, no cross-test state."""
    test_engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield test_engine
    await test_engine.dispose()


@pytest_asyncio.fixture
async def session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)
