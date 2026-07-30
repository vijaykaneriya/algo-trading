"""
infrastructure/database/engine.py

Async SQLAlchemy engine + session factory construction.

Kept as plain functions (not a class) because there's exactly one engine
and one session factory per process — the FastAPI lifespan (app.py)
constructs them once at startup and stores them on app.state, mirroring
exactly how DhanHttpClient is already managed there.
"""

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine


def create_engine(database_url: str, *, echo: bool, pool_size: int, max_overflow: int) -> AsyncEngine:
    """
    Create the async engine.

    NullPool is used automatically by SQLAlchemy for non-Postgres/MySQL
    URLs (e.g. the SQLite URL this module's own tests use) — pool_size/
    max_overflow only take effect against a real PostgreSQL URL, so
    passing them is always safe regardless of backend.
    """
    kwargs = {"echo": echo}
    if database_url.startswith("postgresql"):
        kwargs["pool_size"] = pool_size
        kwargs["max_overflow"] = max_overflow
    return create_async_engine(database_url, **kwargs)


def create_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    """
    expire_on_commit=False: repository methods return ORM objects that
    calling services (PersistenceService, routes) read attributes off of
    AFTER the UnitOfWork's commit — without this, SQLAlchemy would expire
    every attribute on commit and trigger a lazy-load outside the session.
    """
    return async_sessionmaker(engine, expire_on_commit=False)
