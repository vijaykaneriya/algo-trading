"""
api/realtime/auth.py

WebSocket-specific authentication. A browser cannot set a custom
`Authorization` header on a WebSocket upgrade request — this is exactly
why the Angular frontend's `RealtimeService`/`buildSocketUrl()` (see
frontend/src/app/core/realtime/realtime-config.util.ts) appends the
access token as a `?token=` query parameter instead. This module is the
one place that reads it back out and validates it through the SAME
`AuthService.get_current_user()` every REST route already uses — no
separate/duplicate JWT verification logic.
"""

from fastapi import WebSocket

from src.core.exceptions import AuthenticationError
from src.domain.entities.user import User
from src.services.auth_service import AuthService


async def authenticate_websocket(websocket: WebSocket, auth_service: AuthService) -> User | None:
    """Returns the authenticated User, or None if the token is missing/invalid/expired — never raises, since the WebSocket route decides how to close the connection in that case, not this function."""
    token = websocket.query_params.get("token")
    if not token:
        return None
    try:
        return await auth_service.get_current_user(token)
    except AuthenticationError:
        return None
