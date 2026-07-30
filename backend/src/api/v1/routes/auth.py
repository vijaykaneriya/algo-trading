"""
api/v1/routes/auth.py

Authentication endpoints. Prefix: /api/v1/auth (registered in app.py,
deliberately WITHOUT the router-level `dependencies=[Depends(get_current_user)]`
every other router gets — see app.py's own comment — since this router
mixes one public endpoint (login) with two that need a valid token
(logout, me); those two depend on CurrentUserDep individually instead.
"""

from datetime import datetime, timezone

from fastapi import APIRouter
from loguru import logger

from src.api.dependencies.auth import AuthServiceDep, CurrentUserDep
from src.api.v1.schemas.auth import LoginRequest, LoginResponse, LogoutResponse, UserResponse

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/login", response_model=LoginResponse, summary="Authenticate and receive an access token")
async def login(request: LoginRequest, auth_service: AuthServiceDep) -> LoginResponse:
    access_token, expires_at, user = await auth_service.login(request.username_or_email, request.password)
    logger.info(f"AuthService: login success for user '{user.username}'")

    expires_in = max(0, int((expires_at - datetime.now(timezone.utc)).total_seconds()))
    return LoginResponse(access_token=access_token, expires_in=expires_in, user=UserResponse.from_domain(user))


@router.post("/logout", response_model=LogoutResponse, summary="Log out the current session")
async def logout(current_user: CurrentUserDep) -> LogoutResponse:
    """
    Stateless JWT logout — there is no server-side token to revoke yet
    (no blocklist/refresh-token store exists; see the module docstring
    below on why one isn't added here). This endpoint's real job is
    proving the caller held a valid token (via CurrentUserDep) before
    confirming logout, and giving the frontend a clean 200 to react to;
    the actual session ends because the frontend discards the token.
    """
    logger.info(f"AuthService: logout for user '{current_user.username}'")
    return LogoutResponse()


@router.get("/me", response_model=UserResponse, summary="Get the currently authenticated user")
async def get_me(current_user: CurrentUserDep) -> UserResponse:
    return UserResponse.from_domain(current_user)
