"""
infrastructure/repositories/base_repository.py

Generic Repository[ModelT] — the common CRUD every specific repository
inherits, so "add a new persisted concept" means "subclass this with
`model = XModel`", not re-implementing add/get/list/delete nine times.

Every method takes/returns ORM model instances, never raw SQL or rows —
this IS the Repository Pattern boundary: nothing above this layer
(services, routes) ever sees a `select()` statement.
"""

from typing import Generic, TypeVar
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.infrastructure.database.base import Base

ModelT = TypeVar("ModelT", bound=Base)


class BaseRepository(Generic[ModelT]):
    model: type[ModelT]

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, entity: ModelT) -> ModelT:
        self._session.add(entity)
        await self._session.flush()  # assigns defaults (id, created_at) without ending the transaction
        return entity

    async def get_by_id(self, entity_id: UUID) -> ModelT | None:
        return await self._session.get(self.model, entity_id)

    async def list(self, *, limit: int = 100, offset: int = 0) -> list[ModelT]:
        result = await self._session.execute(
            select(self.model).order_by(self.model.created_at.desc()).limit(limit).offset(offset)
        )
        return list(result.scalars().all())

    async def delete(self, entity: ModelT) -> None:
        """Hard delete. Repositories for soft-deletable models override this — see TradeRepository etc."""
        await self._session.delete(entity)

    async def count(self) -> int:
        from sqlalchemy import func

        result = await self._session.execute(select(func.count()).select_from(self.model))
        return int(result.scalar_one())
