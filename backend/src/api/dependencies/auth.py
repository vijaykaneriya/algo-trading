"""
api/dependencies/auth.py

FastAPI dependency providers for authentication — same module-level-
singleton shape as api/dependencies/database.py's PersistenceService
(AuthService is stateless/thin; built once here so it doesn't need
re-wiring the session factory on every request).

get_current_user is the "reusable dependency ... to access the
authenticated user without manually parsing JWTs inside controllers"
the spec asks for — CurrentUserDep is what a route (or, more commonly
in this codebase, an `include_router(..., dependencies=[...])` call in
app.py — see that file) depends on.
"""

from typing import Annotated

from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer

from src.api.dependencies.database import get_session_factory
from src.core.config import get_settings
from src.domain.entities.user import User
from src.services.auth_service import AuthService

_settings = get_settings()
_auth_service = AuthService(
    get_session_factory(),
    jwt_secret_key=_settings.jwt_secret_key,
    jwt_algorithm=_settings.jwt_algorithm,
    jwt_access_token_expire_minutes=_settings.jwt_access_token_expire_minutes,
)

# tokenUrl is relative to the OpenAPI root — only used to populate the
# Swagger "Authorize" dialog's request path; FastAPI itself just reads
# the Authorization header regardless of this value.
_oauth2_scheme = OAuth2PasswordBearer(tokenUrl="api/v1/auth/login", auto_error=True)


def get_auth_service() -> AuthService:
    return _auth_service


async def get_current_user(
    token: Annotated[str, Depends(_oauth2_scheme)],
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> User:
    """Raises AuthenticationError (→ 401, via the global AppError handler) for a missing/invalid/expired token — FastAPI never reaches a route body without a valid, active user once this dependency is in its chain."""
    return await auth_service.get_current_user(token)


AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]
CurrentUserDep = Annotated[User, Depends(get_current_user)]
