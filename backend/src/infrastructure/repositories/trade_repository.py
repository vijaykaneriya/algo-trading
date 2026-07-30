"""infrastructure/repositories/trade_repository.py"""

from datetime import datetime

from sqlalchemy import select

from src.infrastructure.database.models.trading import TradeModel
from src.infrastructure.repositories.base_repository import BaseRepository


class TradeRepository(BaseRepository[TradeModel]):
    model = TradeModel

    async def get_by_trade_id(self, trade_id: str) -> TradeModel | None:
        result = await self._session.execute(select(TradeModel).where(TradeModel.trade_id == trade_id))
        return result.scalar_one_or_none()

    async def list_by_symbol(self, symbol: str, *, limit: int = 100) -> list[TradeModel]:
        result = await self._session.execute(
            select(TradeModel).where(TradeModel.symbol == symbol).order_by(TradeModel.exit_time.desc()).limit(limit)
        )
        return list(result.scalars().all())

    async def list_by_strategy(self, strategy_name: str, *, limit: int = 500) -> list[TradeModel]:
        result = await self._session.execute(
            select(TradeModel)
            .where(TradeModel.strategy_name == strategy_name)
            .order_by(TradeModel.exit_time.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def list_between(self, start: datetime, end: datetime, *, limit: int = 500) -> list[TradeModel]:
        result = await self._session.execute(
            select(TradeModel)
            .where(TradeModel.exit_time >= start, TradeModel.exit_time <= end)
            .order_by(TradeModel.exit_time.desc())
            .limit(limit)
        )
        return list(result.scalars().all())
