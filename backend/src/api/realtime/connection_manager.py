"""
api/realtime/connection_manager.py

Server-side counterpart to the Angular frontend's `SubscriptionManager`
(frontend/src/app/core/realtime/subscription-manager.ts) — tracks which
WebSocket connections are subscribed to which topic/channel, and
broadcasts an event to exactly the connections that asked for it.

Deliberately a plain in-memory registry, not backed by Redis/a message
queue — this is a personal, single-process trading platform; if this
process is ever horizontally scaled, this is the one place that would
need to change (swap the dict for a shared pub/sub backend), same
"single seam to change later" philosophy as everything else in this
codebase's DI layer.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from fastapi import WebSocket
from loguru import logger


def subscription_key(topic: str, channel: str | None = None) -> str:
    """Matches the frontend's own `subscriptionKey()` exactly (core/realtime/models/subscription.model.ts) — `topic:channel` when a channel is given, otherwise bare `topic`."""
    return f"{topic}:{channel}" if channel else topic


@dataclass
class _Connection:
    websocket: WebSocket
    subscriptions: set[str] = field(default_factory=set)


class RealtimeConnectionManager:
    """One instance per process (see `get_connection_manager()` below) — every WebSocket route handler and every backend event source (MarketDataService, future publishers) shares this same registry."""

    def __init__(self) -> None:
        self._connections: dict[WebSocket, _Connection] = {}

    def connect(self, websocket: WebSocket) -> None:
        self._connections[websocket] = _Connection(websocket=websocket)

    def disconnect(self, websocket: WebSocket) -> None:
        self._connections.pop(websocket, None)

    def subscribe(self, websocket: WebSocket, topic: str, channel: str | None = None) -> None:
        conn = self._connections.get(websocket)
        if conn is not None:
            conn.subscriptions.add(subscription_key(topic, channel))

    def unsubscribe(self, websocket: WebSocket, topic: str, channel: str | None = None) -> None:
        conn = self._connections.get(websocket)
        if conn is not None:
            conn.subscriptions.discard(subscription_key(topic, channel))

    @property
    def connection_count(self) -> int:
        return len(self._connections)

    async def broadcast(self, topic: str, message: dict, channel: str | None = None) -> None:
        """
        Sends `message` to every connection subscribed to `topic`
        (+ `channel`, if given). Never raises — a single dead/broken
        connection (the client vanished without a clean close) must not
        stop the event from reaching every other subscriber; it's
        logged and that connection is dropped from the registry instead.
        """
        key = subscription_key(topic, channel)
        dead: list[WebSocket] = []
        for websocket, conn in list(self._connections.items()):
            if key not in conn.subscriptions:
                continue
            try:
                await websocket.send_json(message)
            except Exception as exc:  # noqa: BLE001 — genuinely any send failure means "this socket is gone"
                logger.warning(f"RealtimeConnectionManager: dropping dead connection ({exc})")
                dead.append(websocket)
        for websocket in dead:
            self.disconnect(websocket)


_connection_manager = RealtimeConnectionManager()


def get_connection_manager() -> RealtimeConnectionManager:
    return _connection_manager
