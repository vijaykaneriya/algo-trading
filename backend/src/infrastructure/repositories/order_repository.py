"""infrastructure/repositories/order_repository.py"""

from sqlalchemy import select

from src.infrastructure.database.models.trading import OrderModel
from src.infrastructure.repositories.base_repository import BaseRepository


class OrderRepository(BaseRepository[OrderModel]):
    model = OrderModel

    async def get_by_broker_order_id(self, broker_order_id: str) -> OrderModel | None:
        result = await self._session.execute(
            select(OrderModel).where(OrderModel.broker_order_id == broker_order_id)
        )
        return result.scalar_one_or_none()

    async def list_by_symbol(self, symbol: str, *, limit: int = 100) -> list[OrderModel]:
        result = await self._session.execute(
            select(OrderModel)
            .where(OrderModel.symbol == symbol, OrderModel.deleted_at.is_(None))
            .order_by(OrderModel.placed_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def list_by_strategy(self, strategy_name: str, *, limit: int = 500) -> list[OrderModel]:
        result = await self._session.execute(
            select(OrderModel)
            .where(OrderModel.strategy_name == strategy_name, OrderModel.deleted_at.is_(None))
            .order_by(OrderModel.placed_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def list_by_status(self, status: str, *, limit: int = 100) -> list[OrderModel]:
        result = await self._session.execute(
            select(OrderModel)
            .where(OrderModel.status == status, OrderModel.deleted_at.is_(None))
            .order_by(OrderModel.placed_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def soft_delete(self, order: OrderModel) -> None:
        from datetime import datetime, timezone

        order.deleted_at = datetime.now(timezone.utc)
        await self._session.flush()
