"""infrastructure/repositories/decision_repository.py"""

from sqlalchemy import select

from src.infrastructure.database.models.trading import DecisionModel
from src.infrastructure.repositories.base_repository import BaseRepository


class DecisionRepository(BaseRepository[DecisionModel]):
    model = DecisionModel

    async def list_by_symbol(self, symbol: str, *, limit: int = 100) -> list[DecisionModel]:
        result = await self._session.execute(
            select(DecisionModel)
            .where(DecisionModel.symbol == symbol)
            .order_by(DecisionModel.decision_timestamp.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def list_by_strategy(self, strategy_name: str, *, limit: int = 100) -> list[DecisionModel]:
        result = await self._session.execute(
            select(DecisionModel)
            .where(DecisionModel.strategy_name == strategy_name)
            .order_by(DecisionModel.decision_timestamp.desc())
            .limit(limit)
        )
        return list(result.scalars().all())
