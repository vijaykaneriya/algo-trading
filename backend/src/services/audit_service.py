"""
services/audit_service.py

AuditService — audit/system events that don't have a matching primary
entity write to piggyback on (PersistenceService's record_*() methods
already log SIGNAL_GENERATED / ORDER_PLACED / ORDER_REJECTED /
TRADE_EXIT / RISK_VIOLATION atomically alongside their primary write).
This service covers the rest of the required audit trail: order
modification/cancellation, trade entry, system errors, and configuration
changes — plus the read path behind GET /audit/logs.
"""

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.infrastructure.database.models.audit import AuditLogModel
from src.infrastructure.database.unit_of_work import UnitOfWork


class AuditService:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def log_order_modified(self, order_id: str, changes: dict) -> None:
        async with UnitOfWork(self._session_factory) as uow:
            await uow.audit.log_action("ORDER_MODIFIED", "Order", order_id, details=changes)

    async def log_order_cancelled(self, order_id: str, reason: str | None = None) -> None:
        async with UnitOfWork(self._session_factory) as uow:
            await uow.audit.log_action("ORDER_CANCELLED", "Order", order_id, details={"reason": reason})

    async def log_trade_entry(self, symbol: str, strategy_name: str, details: dict | None = None) -> None:
        async with UnitOfWork(self._session_factory) as uow:
            await uow.audit.log_action(
                "TRADE_ENTRY", "Position", symbol, details={"strategy_name": strategy_name, **(details or {})}
            )

    async def log_system_error(self, message: str, module: str | None = None, details: dict | None = None) -> None:
        async with UnitOfWork(self._session_factory) as uow:
            await uow.audit.log_system_event("ERROR", message, module=module, details=details)
            await uow.audit.log_action("SYSTEM_ERROR", "System", None, details={"message": message, "module": module})

    async def log_config_change(self, key: str, old_value, new_value) -> None:
        async with UnitOfWork(self._session_factory) as uow:
            await uow.audit.log_action(
                "CONFIG_CHANGE", "ApplicationConfig", key, details={"old": old_value, "new": new_value}
            )

    async def log_trade_lifecycle_event(self, trade_id: str, event_type: str, details: dict) -> None:
        """
        Step 13 addition — records a TradeManagementEngine lifecycle event
        (target hit, stop hit, partial exit, breakeven, recovery, archive)
        for GET /audit/logs. Reuses log_action() generically rather than
        adding a dedicated method per event type, since TradeEventType
        already enumerates the full, closed set of event names.
        """
        async with UnitOfWork(self._session_factory) as uow:
            await uow.audit.log_action(f"TRADE_{event_type}", "ManagedTrade", trade_id, details=details)

    async def log_strategy_event(self, name: str, event_type: str, details: dict, *, actor: str = "system") -> None:
        """
        Strategy Builder Framework (Step S1) addition — records a builder
        lifecycle event (created, definition_saved, validated, published,
        deployed, archived, deleted, version_created, version_restored,
        version_rolled_back) for GET /audit/logs?entity_type=Strategy.
        Reuses log_action() generically, same shape as
        log_trade_lifecycle_event() above. `actor` is the authenticated
        operator's username when the route has one available (the first
        caller in this codebase to pass anything but the "system" default).
        """
        async with UnitOfWork(self._session_factory) as uow:
            await uow.audit.log_action(f"STRATEGY_{event_type}", "Strategy", name, details=details, actor=actor)

    async def get_logs(
        self, *, action: str | None = None, entity_type: str | None = None, limit: int = 100
    ) -> list[AuditLogModel]:
        async with UnitOfWork(self._session_factory) as uow:
            return await uow.audit.list_logs(action=action, entity_type=entity_type, limit=limit)
