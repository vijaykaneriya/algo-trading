"""infrastructure/repositories/risk_repository.py"""

from sqlalchemy import select

from src.infrastructure.database.models.account import RiskEventModel
from src.infrastructure.repositories.base_repository import BaseRepository


class RiskRepository(BaseRepository[RiskEventModel]):
    model = RiskEventModel

    async def list_violations(self, *, limit: int = 100) -> list[RiskEventModel]:
        result = await self._session.execute(
            select(RiskEventModel)
            .where(RiskEventModel.allowed.is_(False))
            .order_by(RiskEventModel.occurred_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def list_by_symbol(self, symbol: str, *, limit: int = 100) -> list[RiskEventModel]:
        result = await self._session.execute(
            select(RiskEventModel)
            .where(RiskEventModel.symbol == symbol)
            .order_by(RiskEventModel.occurred_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())
