"""
api/realtime/websocket_routes.py

The one WebSocket endpoint this backend exposes to the browser —
`GET /ws` (deliberately NOT under `/api/v1`, matching the frontend's
`ApplicationEnvironment.wsBaseUrl` exactly: `ws://<host>/ws`, see
frontend/src/environments/environment.ts). This is the server side of
Frontend Step 5's Real-Time Communication Foundation
(`core/realtime/README.md`) — before this route existed, `RealtimeService`
was genuinely, correctly retrying against an endpoint that simply wasn't
there yet; this is that "future backend work" the frontend's own docs
called out.

Wire protocol (matches the frontend's `ConnectionManager`/
`SubscriptionManager`/`EventRouter` exactly — see core/realtime/*.ts):
  - Auth: `?token=<JWT>` query param (browsers can't set a WebSocket
    Authorization header) — see auth.py.
  - Client → server: `{"type": "subscribe"|"unsubscribe", "topic": str,
    "channel"?: str}`. Anything else received (the frontend's own
    heartbeat ping, `{"type":"ping"}` by default) is answered with a
    `system`/`pong` envelope — see the note below on why this matters
    even when no real market data is flowing.
  - Server → client: `{"category": "market"|"trade"|"order"|"risk"|
    "strategy"|"broker"|"system"|"notification", "type": str,
    "payload": <event-specific>}` — `EventRouter.parse()` on the
    frontend drops anything that doesn't match this shape, so malformed
    input never reaches a component.

Why every non-subscribe/unsubscribe message gets a pong reply: the
frontend's heartbeat liveness is "did ANY message arrive recently," not
"did a specific pong arrive" (see ConnectionManager's own docstring on
why — the real backend's heartbeat reply shape wasn't known when that
was written). If this backend only ever sent messages when a real
market tick occurred, the connection would look "unhealthy" and get
force-reconnected the moment the market is closed or Dhan's feed isn't
connected, even though the WebSocket itself is perfectly fine — so
every inbound ping gets an explicit reply, independent of whether any
real data source is producing events right now.
"""

import json

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from loguru import logger

from src.api.dependencies.auth import AuthServiceDep
from src.api.realtime.auth import authenticate_websocket
from src.api.realtime.connection_manager import get_connection_manager

router = APIRouter()


@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket, auth_service: AuthServiceDep) -> None:
    user = await authenticate_websocket(websocket, auth_service)
    if user is None:
        # Closed WITHOUT ever calling accept() — this rejects the
        # upgrade itself, the WebSocket equivalent of a 401, rather than
        # accepting a connection just to immediately drop it.
        await websocket.close(code=4401, reason="Unauthorized")
        return

    manager = get_connection_manager()
    await websocket.accept()
    manager.connect(websocket)
    logger.info(f"WebSocket connected: user={user.username}")

    try:
        while True:
            raw = await websocket.receive_text()
            try:
                message = json.loads(raw)
            except (json.JSONDecodeError, TypeError):
                logger.warning(f"WebSocket: received malformed (non-JSON) message from {user.username} — dropped")
                continue

            message_type = message.get("type") if isinstance(message, dict) else None
            topic = message.get("topic") if isinstance(message, dict) else None
            channel = message.get("channel") if isinstance(message, dict) else None

            if message_type == "subscribe" and topic:
                manager.subscribe(websocket, topic, channel)
                logger.info(f"WebSocket: {user.username} subscribed to '{topic}'" + (f":{channel}" if channel else ""))
            elif message_type == "unsubscribe" and topic:
                manager.unsubscribe(websocket, topic, channel)
                logger.info(f"WebSocket: {user.username} unsubscribed from '{topic}'" + (f":{channel}" if channel else ""))
            else:
                # Not a recognized subscribe/unsubscribe — treat as a
                # heartbeat ping (or any other client-side keepalive) and
                # answer it. See module docstring on why this reply
                # matters even when no real event is being broadcast.
                await websocket.send_json({"category": "system", "type": "pong", "payload": {}})
    except WebSocketDisconnect:
        pass
    finally:
        manager.disconnect(websocket)
        logger.info(f"WebSocket disconnected: user={user.username}")
