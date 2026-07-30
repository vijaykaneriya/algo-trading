"""
api/dependencies/database.py

FastAPI dependency providers for the persistence layer.

Engine + session factory are built once at import time, same pattern as
every other cross-request singleton in this codebase (SignalEngine,
BrokerRegistry, RiskManager, TradeManagementEngine) — a real async
engine doesn't open any connection until first use, so constructing it
eagerly is safe and matches how DhanBroker's own DhanHttpClient is
handled.

PersistenceService/AuditService are thin and stateless (every method
opens its own UnitOfWork), so they don't strictly need to be singletons
— but building them once here avoids re-wiring the session factory on
every request.
"""

from pathlib import Path
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from src.core.config import Settings, get_settings
from src.infrastructure.database.engine import create_engine, create_session_factory
from src.services.audit_service import AuditService
from src.services.database_admin_service import DatabaseAdminService
from src.services.persistence_service import PersistenceService


def _build_engine(settings: Settings) -> AsyncEngine:
    return create_engine(
        settings.database_url,
        echo=settings.database_echo,
        pool_size=settings.database_pool_size,
        max_overflow=settings.database_max_overflow,
    )


_settings = get_settings()
_engine = _build_engine(_settings)
_session_factory = create_session_factory(_engine)
_persistence_service = PersistenceService(_session_factory)
_audit_service = AuditService(_session_factory)
_db_admin_service = DatabaseAdminService(
    _engine, _settings.database_url, _persistence_service, Path(_settings.database_backup_dir)
)


def get_engine() -> AsyncEngine:
    return _engine


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    return _session_factory


def get_persistence_service() -> PersistenceService:
    return _persistence_service


def get_audit_service() -> AuditService:
    return _audit_service


def get_db_admin_service() -> DatabaseAdminService:
    return _db_admin_service


PersistenceServiceDep = Annotated[PersistenceService, Depends(get_persistence_service)]
AuditServiceDep = Annotated[AuditService, Depends(get_audit_service)]
DatabaseAdminServiceDep = Annotated[DatabaseAdminService, Depends(get_db_admin_service)]
