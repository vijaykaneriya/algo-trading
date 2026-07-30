"""infrastructure/repositories/strategy_repository.py"""

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from src.infrastructure.database.models.trading import StrategyModel
from src.infrastructure.repositories.base_repository import BaseRepository


class StrategyRepository(BaseRepository[StrategyModel]):
    model = StrategyModel

    async def get_by_name(self, name: str) -> StrategyModel | None:
        result = await self._session.execute(select(StrategyModel).where(StrategyModel.name == name))
        return result.scalar_one_or_none()

    async def get_or_create(self, name: str, *, default_config: dict | None = None) -> StrategyModel:
        """Idempotent — SignalRepository/callers resolve a strategy_id without needing to check existence first. default_config only applies on first creation, never overwrites an existing row's config.

        Race-safe: a strategy's first-ever Signal/Decision/Order can persist via
        independent concurrent asyncio tasks (see api/dependencies/signal_engine.py,
        decision_monitor.py, trading_orchestrator.py), each in its own UnitOfWork/
        session — two can both see no existing row and both attempt the insert. The
        loser's flush raises IntegrityError; catch it, roll back, and re-read instead
        of surfacing a spurious persistence failure. get_or_create() is always the
        first write in its UnitOfWork block at every real call site, so the rollback
        here never discards other pending work.
        """
        existing = await self.get_by_name(name)
        if existing is not None:
            return existing
        try:
            return await self.add(StrategyModel(name=name, config=default_config or {}))
        except IntegrityError:
            await self._session.rollback()
            existing = await self.get_by_name(name)
            if existing is not None:
                return existing
            raise

    async def list_active(self) -> list[StrategyModel]:
        result = await self._session.execute(
            select(StrategyModel).where(StrategyModel.is_active.is_(True), StrategyModel.deleted_at.is_(None))
        )
        return list(result.scalars().all())

    async def list_all(self) -> list[StrategyModel]:
        """Every non-deleted strategy row, regardless of status — backs the Strategy Management list endpoint."""
        result = await self._session.execute(
            select(StrategyModel).where(StrategyModel.deleted_at.is_(None)).order_by(StrategyModel.name)
        )
        return list(result.scalars().all())

    async def soft_delete(self, strategy: StrategyModel) -> None:
        """Strategy Builder Framework (Step S1) — same pattern as OrderRepository.soft_delete()."""
        from datetime import datetime, timezone

        strategy.deleted_at = datetime.now(timezone.utc)
        await self._session.flush()
