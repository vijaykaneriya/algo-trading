"""infrastructure/repositories/strategy_version_repository.py"""

from uuid import UUID

from sqlalchemy import select

from src.infrastructure.database.models.trading import StrategyVersionModel
from src.infrastructure.repositories.base_repository import BaseRepository


class StrategyVersionRepository(BaseRepository[StrategyVersionModel]):
    model = StrategyVersionModel

    async def list_by_strategy(self, strategy_id: UUID) -> list[StrategyVersionModel]:
        result = await self._session.execute(
            select(StrategyVersionModel)
            .where(StrategyVersionModel.strategy_id == strategy_id)
            .order_by(StrategyVersionModel.created_at.desc())
        )
        return list(result.scalars().all())

    async def get_by_strategy_and_version(self, strategy_id: UUID, version: str) -> StrategyVersionModel | None:
        result = await self._session.execute(
            select(StrategyVersionModel).where(
                StrategyVersionModel.strategy_id == strategy_id, StrategyVersionModel.version == version
            )
        )
        return result.scalar_one_or_none()
