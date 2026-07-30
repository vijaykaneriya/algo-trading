"""infrastructure/repositories/user_repository.py"""

from sqlalchemy import or_, select

from src.infrastructure.database.models.user import UserModel
from src.infrastructure.repositories.base_repository import BaseRepository


class UserRepository(BaseRepository[UserModel]):
    model = UserModel

    async def get_by_username(self, username: str) -> UserModel | None:
        result = await self._session.execute(select(UserModel).where(UserModel.username == username))
        return result.scalar_one_or_none()

    async def get_by_email(self, email: str) -> UserModel | None:
        result = await self._session.execute(select(UserModel).where(UserModel.email == email))
        return result.scalar_one_or_none()

    async def get_by_username_or_email(self, value: str) -> UserModel | None:
        """LoginRequest accepts either — one query, not two, so a login attempt is one round-trip either way."""
        result = await self._session.execute(
            select(UserModel).where(or_(UserModel.username == value, UserModel.email == value))
        )
        return result.scalar_one_or_none()
