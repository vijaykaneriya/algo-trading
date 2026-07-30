"""
infrastructure/repositories/configuration_repository.py

ConfigurationRepository — covers ApplicationConfig, BrokerConfig,
TradingSession, and MarketSession together, rather than four separate
repository classes. The task names exactly 9 repositories
(TradeRepository ... AuditRepository); these four tables are all
"operational configuration/session state" in nature, so they share one
repository the same way AuditRepository (below) covers both audit_logs
and system_logs — consolidation by concern, not a table-per-repository
mechanical mapping.
"""

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.infrastructure.database.models.config import (
    ApplicationConfigModel,
    BrokerConfigModel,
    MarketSessionModel,
    TradingSessionModel,
)


class ConfigurationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    # ── Application config (generic key/value) ──────────────────

    async def get_config(self, key: str) -> ApplicationConfigModel | None:
        result = await self._session.execute(
            select(ApplicationConfigModel).where(ApplicationConfigModel.key == key)
        )
        return result.scalar_one_or_none()

    async def set_config(self, key: str, value: dict, *, description: str | None = None) -> ApplicationConfigModel:
        existing = await self.get_config(key)
        if existing is not None:
            existing.value = value
            if description is not None:
                existing.description = description
            await self._session.flush()
            return existing
        entity = ApplicationConfigModel(key=key, value=value, description=description)
        self._session.add(entity)
        await self._session.flush()
        return entity

    async def list_config(self) -> list[ApplicationConfigModel]:
        result = await self._session.execute(select(ApplicationConfigModel))
        return list(result.scalars().all())

    # ── Broker config ─────────────────────────────────────────────

    async def get_broker_config(self, mode: str) -> BrokerConfigModel | None:
        result = await self._session.execute(select(BrokerConfigModel).where(BrokerConfigModel.mode == mode))
        return result.scalar_one_or_none()

    async def upsert_broker_config(self, mode: str, **fields) -> BrokerConfigModel:
        existing = await self.get_broker_config(mode)
        if existing is not None:
            for field, value in fields.items():
                setattr(existing, field, value)
            await self._session.flush()
            return existing
        entity = BrokerConfigModel(mode=mode, **fields)
        self._session.add(entity)
        await self._session.flush()
        return entity

    # ── Trading sessions ────────────────────────────────────────────

    async def start_trading_session(self, mode: str, initial_capital: float | None, started_at: datetime) -> TradingSessionModel:
        entity = TradingSessionModel(mode=mode, started_at=started_at, initial_capital=initial_capital)
        self._session.add(entity)
        await self._session.flush()
        return entity

    async def end_trading_session(self, session: TradingSessionModel, ended_at: datetime, final_capital: float | None) -> None:
        session.ended_at = ended_at
        session.final_capital = final_capital
        await self._session.flush()

    async def get_latest_trading_session(self, mode: str) -> TradingSessionModel | None:
        result = await self._session.execute(
            select(TradingSessionModel)
            .where(TradingSessionModel.mode == mode)
            .order_by(TradingSessionModel.started_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    # ── Market sessions (simple trading-day calendar) ───────────────

    async def get_market_session(self, session_date: datetime) -> MarketSessionModel | None:
        result = await self._session.execute(
            select(MarketSessionModel).where(MarketSessionModel.session_date == session_date)
        )
        return result.scalar_one_or_none()

    async def upsert_market_session(
        self, session_date: datetime, open_time: datetime, close_time: datetime, is_trading_day: bool = True
    ) -> MarketSessionModel:
        existing = await self.get_market_session(session_date)
        if existing is not None:
            existing.open_time = open_time
            existing.close_time = close_time
            existing.is_trading_day = is_trading_day
            await self._session.flush()
            return existing
        entity = MarketSessionModel(
            session_date=session_date, open_time=open_time, close_time=close_time, is_trading_day=is_trading_day
        )
        self._session.add(entity)
        await self._session.flush()
        return entity
