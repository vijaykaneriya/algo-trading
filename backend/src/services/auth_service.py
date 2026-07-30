"""
services/auth_service.py

AuthService — the sole caller of UnitOfWork for user data (same
"single-repo user of the shared UoW plumbing" shape as AuditService),
and the only thing that ever sees a UserModel's hashed_password. Every
method returns the plain `domain.entities.user.User` dataclass, never a
UserModel — callers (routes, the get_current_user dependency) never
touch the ORM layer directly, and can't accidentally serialize a hash
into a response.

Deliberately has zero imports from trading engines/services — the
Scope's "authentication must remain isolated from trading business
logic" is enforced by this file simply never importing anything under
services/ other than its own UnitOfWork/security primitives.
"""

from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.core.exceptions import AuthenticationError
from src.core.security import create_access_token, decode_access_token, hash_password, verify_password
from src.domain.entities.user import Role, User
from src.infrastructure.database.models.user import UserModel
from src.infrastructure.database.unit_of_work import UnitOfWork


def _to_domain_user(model: UserModel) -> User:
    known_roles = {role.value for role in Role}
    return User(
        id=str(model.id),
        username=model.username,
        email=model.email,
        display_name=model.display_name,
        # Unrecognized role strings are dropped, not trusted as-is — same
        # rule the Angular frontend's toAuthUser() mapper applies, so a
        # stale/typo'd role in the DB can't silently grant an access
        # check that only checks membership in the known Role enum.
        roles=tuple(Role(r) for r in model.roles if r in known_roles),
        is_active=model.is_active,
        last_login_at=model.last_login_at,
    )


class AuthService:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        *,
        jwt_secret_key: str,
        jwt_algorithm: str,
        jwt_access_token_expire_minutes: int,
    ) -> None:
        self._session_factory = session_factory
        self._jwt_secret_key = jwt_secret_key
        self._jwt_algorithm = jwt_algorithm
        self._jwt_access_token_expire_minutes = jwt_access_token_expire_minutes

    async def login(self, username_or_email: str, password: str) -> tuple[str, datetime, User]:
        """
        Verifies credentials and issues an access token.

        Raises AuthenticationError for EVERY failure case (user not
        found, wrong password, inactive account) with the same generic
        message — distinguishing them in the response would let a caller
        enumerate valid usernames by timing/message differences.
        """
        async with UnitOfWork(self._session_factory) as uow:
            model = await uow.users.get_by_username_or_email(username_or_email)
            if model is None or not verify_password(password, model.hashed_password):
                raise AuthenticationError("Incorrect username/email or password.")
            if not model.is_active:
                raise AuthenticationError("Incorrect username/email or password.")

            model.last_login_at = datetime.now(timezone.utc)
            await uow.session.flush()
            user = _to_domain_user(model)

        token, expires_at = create_access_token(
            subject=user.id,
            secret_key=self._jwt_secret_key,
            algorithm=self._jwt_algorithm,
            expires_minutes=self._jwt_access_token_expire_minutes,
        )
        return token, expires_at, user

    async def get_current_user(self, token: str) -> User:
        """Decodes `token` and loads the user fresh from the database (not from the token's own claims) — so a deactivated account or a changed role takes effect on the very next request, not only after the token expires."""
        payload = decode_access_token(token, secret_key=self._jwt_secret_key, algorithm=self._jwt_algorithm)
        user_id = payload.get("sub")
        if not user_id:
            raise AuthenticationError()

        user = await self.get_user_by_id(user_id)
        if user is None or not user.is_active:
            raise AuthenticationError()
        return user

    async def get_user_by_id(self, user_id: str) -> User | None:
        try:
            entity_id = UUID(user_id)
        except ValueError:
            # A malformed (non-UUID) `sub` claim — a forged/corrupted
            # token, not a server error.
            return None

        async with UnitOfWork(self._session_factory) as uow:
            model = await uow.users.get_by_id(entity_id)
            return _to_domain_user(model) if model is not None else None

    async def create_user(
        self,
        *,
        username: str,
        email: str,
        password: str,
        display_name: str,
        roles: tuple[Role, ...] = (Role.VIEWER,),
    ) -> User:
        """Used by scripts/create_user.py only — there is no registration API (out of scope; see the frontend's login page, which also has none)."""
        async with UnitOfWork(self._session_factory) as uow:
            model = UserModel(
                username=username,
                email=email,
                hashed_password=hash_password(password),
                display_name=display_name,
                roles=[role.value for role in roles],
                is_active=True,
            )
            await uow.users.add(model)
            return _to_domain_user(model)
