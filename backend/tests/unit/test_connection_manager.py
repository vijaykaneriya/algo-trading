"""
tests/unit/test_connection_manager.py

RealtimeConnectionManager is exercised directly with a fake WebSocket
(no real network / TestClient needed — that's test_websocket_api.py's
job, which additionally proves the FastAPI route wiring and auth work).
"""

from unittest.mock import AsyncMock

import pytest

from src.api.realtime.connection_manager import RealtimeConnectionManager, subscription_key


def test_subscription_key_matches_frontend_convention():
    assert subscription_key("market") == "market"
    assert subscription_key("market", "NIFTY") == "market:NIFTY"
    assert subscription_key("market", None) == "market"


@pytest.fixture
def manager() -> RealtimeConnectionManager:
    return RealtimeConnectionManager()


@pytest.fixture
def fake_ws() -> AsyncMock:
    return AsyncMock()


class TestBroadcast:
    async def test_broadcasts_only_to_subscribed_connections(self, manager, fake_ws):
        other_ws = AsyncMock()
        manager.connect(fake_ws)
        manager.connect(other_ws)
        manager.subscribe(fake_ws, "market")

        await manager.broadcast("market", {"category": "market", "type": "tick", "payload": {}})

        fake_ws.send_json.assert_awaited_once()
        other_ws.send_json.assert_not_awaited()

    async def test_channel_scoped_subscriptions_only_receive_matching_channel(self, manager, fake_ws):
        manager.connect(fake_ws)
        manager.subscribe(fake_ws, "market", "NIFTY")

        await manager.broadcast("market", {"payload": "wrong-channel"}, channel="BANKNIFTY")
        fake_ws.send_json.assert_not_awaited()

        await manager.broadcast("market", {"payload": "right-channel"}, channel="NIFTY")
        fake_ws.send_json.assert_awaited_once()

    async def test_unsubscribe_stops_further_delivery(self, manager, fake_ws):
        manager.connect(fake_ws)
        manager.subscribe(fake_ws, "market")
        manager.unsubscribe(fake_ws, "market")

        await manager.broadcast("market", {"payload": {}})
        fake_ws.send_json.assert_not_awaited()

    async def test_a_dead_connection_is_dropped_without_stopping_delivery_to_others(self, manager, fake_ws):
        healthy_ws = AsyncMock()
        fake_ws.send_json.side_effect = RuntimeError("connection closed")
        manager.connect(fake_ws)
        manager.connect(healthy_ws)
        manager.subscribe(fake_ws, "market")
        manager.subscribe(healthy_ws, "market")

        await manager.broadcast("market", {"payload": {}})

        healthy_ws.send_json.assert_awaited_once()
        assert manager.connection_count == 1  # the dead one was dropped


def test_disconnect_removes_the_connection(manager, fake_ws):
    manager.connect(fake_ws)
    assert manager.connection_count == 1
    manager.disconnect(fake_ws)
    assert manager.connection_count == 0


def test_disconnect_is_a_no_op_for_an_unknown_connection(manager, fake_ws):
    manager.disconnect(fake_ws)  # never connected — must not raise
    assert manager.connection_count == 0


def test_subscribe_before_connect_is_a_no_op_not_a_crash(manager, fake_ws):
    # A connection must be registered via connect() before subscribe()
    # can track anything for it — calling subscribe() first (a caller
    # bug) must not raise.
    manager.subscribe(fake_ws, "market")
    assert manager.connection_count == 0
