"""
infrastructure/repositories/audit_repository.py

AuditRepository — covers both AuditLogModel (business actions) and
SystemLogModel (technical errors). See ConfigurationRepository's
docstring for why: consolidation by concern (both are "immutable,
append-only log trails"), not a forced one-repository-per-table split.
"""

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.infrastructure.database.models.audit import AuditLogModel, SystemLogModel


class AuditRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    # ── Audit log (business actions) ────────────────────────────

    async def log_action(
        self,
        action: str,
        entity_type: str,
        entity_id: str | None = None,
        actor: str = "system",
        details: dict | None = None,
    ) -> AuditLogModel:
        entity = AuditLogModel(
            action=action, entity_type=entity_type, entity_id=entity_id, actor=actor, details=details or {}
        )
        self._session.add(entity)
        await self._session.flush()
        return entity

    async def list_logs(
        self, *, action: str | None = None, entity_type: str | None = None, limit: int = 100
    ) -> list[AuditLogModel]:
        query = select(AuditLogModel)
        if action is not None:
            query = query.where(AuditLogModel.action == action)
        if entity_type is not None:
            query = query.where(AuditLogModel.entity_type == entity_type)
        query = query.order_by(AuditLogModel.timestamp.desc()).limit(limit)
        result = await self._session.execute(query)
        return list(result.scalars().all())

    # ── System log (technical errors/warnings) ──────────────────

    async def log_system_event(
        self, level: str, message: str, module: str | None = None, details: dict | None = None
    ) -> SystemLogModel:
        entity = SystemLogModel(level=level, message=message, module=module, details=details or {})
        self._session.add(entity)
        await self._session.flush()
        return entity

    async def list_system_logs(self, *, level: str | None = None, limit: int = 100) -> list[SystemLogModel]:
        query = select(SystemLogModel)
        if level is not None:
            query = query.where(SystemLogModel.level == level)
        query = query.order_by(SystemLogModel.timestamp.desc()).limit(limit)
        result = await self._session.execute(query)
        return list(result.scalars().all())
