"""infrastructure/repositories/position_repository.py"""

from sqlalchemy import select

from src.infrastructure.database.models.trading import PositionModel
from src.infrastructure.repositories.base_repository import BaseRepository


class PositionRepository(BaseRepository[PositionModel]):
    model = PositionModel

    async def list_open(self) -> list[PositionModel]:
        result = await self._session.execute(select(PositionModel).where(PositionModel.status == "OPEN"))
        return list(result.scalars().all())

    async def list_by_symbol(self, symbol: str, *, limit: int = 100) -> list[PositionModel]:
        result = await self._session.execute(
            select(PositionModel)
            .where(PositionModel.symbol == symbol)
            .order_by(PositionModel.entry_time.desc())
            .limit(limit)
        )
        return list(result.scalars().all())
