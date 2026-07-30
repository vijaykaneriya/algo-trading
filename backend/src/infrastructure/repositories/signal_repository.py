"""infrastructure/repositories/signal_repository.py"""

from sqlalchemy import select

from src.infrastructure.database.models.trading import SignalModel
from src.infrastructure.repositories.base_repository import BaseRepository


class SignalRepository(BaseRepository[SignalModel]):
    model = SignalModel

    async def list_by_symbol(self, symbol: str, *, limit: int = 100) -> list[SignalModel]:
        result = await self._session.execute(
            select(SignalModel)
            .where(SignalModel.symbol == symbol)
            .order_by(SignalModel.candle_timestamp.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def list_by_strategy(self, strategy_name: str, *, limit: int = 100) -> list[SignalModel]:
        result = await self._session.execute(
            select(SignalModel)
            .where(SignalModel.strategy_name == strategy_name)
            .order_by(SignalModel.candle_timestamp.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def exists_for_candle(self, symbol: str, candle_timestamp) -> bool:
        """Used to keep persisted signal history idempotent to repeated evaluate() calls (Step 9's own dedup)."""
        result = await self._session.execute(
            select(SignalModel.id).where(
                SignalModel.symbol == symbol, SignalModel.candle_timestamp == candle_timestamp
            )
        )
        return result.scalar_one_or_none() is not None
