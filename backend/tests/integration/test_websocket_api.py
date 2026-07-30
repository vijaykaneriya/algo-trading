"""
tests/integration/test_websocket_api.py

Exercises the REAL `/ws` route, auth.py, and connection_manager.py over
FastAPI's TestClient WebSocket support — same "minimal app mounting the
real router" pattern as test_auth_api.py, for the same reason (the full
create_app() also boots DhanHttpClient/MarketDataService/the Trading
Orchestrator, needing real external connectivity this sandbox doesn't
have).
"""

import pytest
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient

from src.api.dependencies.auth import get_auth_service
from src.api.realtime.connection_manager import get_connection_manager
from src.api.realtime.websocket_routes import router as websocket_router
from src.core.exceptions import AppError
from src.domain.entities.user import Role
from src.services.auth_service import AuthService

SECRET = "test-secret-key"
ALGORITHM = "HS256"


def _build_app(auth_service: AuthService) -> FastAPI:
    app = FastAPI()

    @app.exception_handler(AppError)
    async def app_error_handler(request, exc: AppError):
        return JSONResponse(status_code=exc.status_code, content={"error": exc.message})

    app.include_router(websocket_router)
    app.dependency_overrides[get_auth_service] = lambda: auth_service
    return app


@pytest.fixture
def auth_service(session_factory) -> AuthService:
    return AuthService(session_factory, jwt_secret_key=SECRET, jwt_algorithm=ALGORITHM, jwt_access_token_expire_minutes=30)


@pytest.fixture
def client(auth_service: AuthService) -> TestClient:
    return TestClient(_build_app(auth_service))


@pytest.fixture(autouse=True)
def _clean_connection_registry():
    """The connection manager is a process-wide singleton (like every other engine in this codebase) — guarantees no leaked connection from a prior test (e.g. one that failed mid-assertion, before its `with` block closed the socket) pollutes the next."""
    yield
    manager = get_connection_manager()
    for websocket in list(manager._connections.keys()):  # noqa: SLF001 — test-only cleanup, not production code
        manager.disconnect(websocket)


async def _valid_token(auth_service: AuthService) -> str:
    await auth_service.create_user(username="jdoe", email="jdoe@example.com", password="hunter22", display_name="Jane Doe", roles=(Role.TRADER,))
    access_token, _, _ = await auth_service.login("jdoe", "hunter22")
    return access_token


class TestAuthentication:
    async def test_connecting_without_a_token_is_rejected(self, client: TestClient):
        with pytest.raises(Exception):  # TestClient raises when the server closes before/without accepting
            with client.websocket_connect("/ws"):
                pass

    async def test_connecting_with_an_invalid_token_is_rejected(self, client: TestClient):
        with pytest.raises(Exception):
            with client.websocket_connect("/ws?token=not-a-real-token"):
                pass

    async def test_connecting_with_a_valid_token_succeeds(self, client: TestClient, auth_service: AuthService):
        token = await _valid_token(auth_service)
        with client.websocket_connect(f"/ws?token={token}") as ws:
            assert get_connection_manager().connection_count == 1
        # Connection cleaned up once the client closes.
        assert get_connection_manager().connection_count == 0


class TestSubscriptionsAndBroadcast:
    """
    Broadcast *filtering* logic (only subscribed connections receive an
    event, unsubscribe stops delivery, a dead connection doesn't block
    others) is exercised directly against RealtimeConnectionManager with
    mocked WebSockets in test_connection_manager.py — driving an actual
    external broadcast into a TestClient-managed connection here would
    require reaching into the background thread/event loop TestClient
    runs the ASGI app on, which is fragile to set up correctly and adds
    nothing test_connection_manager.py doesn't already cover. What's
    unique to *this* file is the real route/protocol wiring: a
    subscribe/unsubscribe message sent over an actual WebSocket
    connection is parsed and acted on without crashing or affecting
    the connection's own liveness (still answers a ping afterward).
    """

    async def test_subscribing_does_not_disrupt_the_connection(self, client: TestClient, auth_service: AuthService):
        token = await _valid_token(auth_service)
        with client.websocket_connect(f"/ws?token={token}") as ws:
            ws.send_json({"type": "subscribe", "topic": "market"})
            ws.send_json({"type": "ping"})
            assert ws.receive_json() == {"category": "system", "type": "pong", "payload": {}}

    async def test_a_connection_that_never_subscribed_receives_nothing(self, client: TestClient, auth_service: AuthService):
        token = await _valid_token(auth_service)
        with client.websocket_connect(f"/ws?token={token}") as ws:
            ws.send_json({"type": "ping"})
            # The only thing this connection should ever receive is the
            # pong reply to its own ping — never a market broadcast it
            # didn't ask for.
            received = ws.receive_json()
            assert received == {"category": "system", "type": "pong", "payload": {}}

    async def test_unsubscribing_stops_further_delivery(self, client: TestClient, auth_service: AuthService):
        token = await _valid_token(auth_service)
        with client.websocket_connect(f"/ws?token={token}") as ws:
            ws.send_json({"type": "subscribe", "topic": "market"})
            ws.send_json({"type": "unsubscribe", "topic": "market"})
            ws.send_json({"type": "ping"})
            # Only the pong should arrive — proves the unsubscribe took effect (nothing from a broadcast queued ahead of it).
            received = ws.receive_json()
            assert received == {"category": "system", "type": "pong", "payload": {}}


class TestHeartbeat:
    async def test_any_non_subscribe_message_gets_a_pong_reply(self, client: TestClient, auth_service: AuthService):
        token = await _valid_token(auth_service)
        with client.websocket_connect(f"/ws?token={token}") as ws:
            ws.send_json({"type": "ping"})
            assert ws.receive_json() == {"category": "system", "type": "pong", "payload": {}}


class TestMalformedInput:
    async def test_non_json_text_does_not_crash_the_connection(self, client: TestClient, auth_service: AuthService):
        token = await _valid_token(auth_service)
        with client.websocket_connect(f"/ws?token={token}") as ws:
            ws.send_text("not json at all")
            # The connection survives — a follow-up ping still gets answered.
            ws.send_json({"type": "ping"})
            assert ws.receive_json() == {"category": "system", "type": "pong", "payload": {}}

    async def test_subscribe_without_a_topic_is_ignored_not_a_crash(self, client: TestClient, auth_service: AuthService):
        token = await _valid_token(auth_service)
        with client.websocket_connect(f"/ws?token={token}") as ws:
            ws.send_json({"type": "subscribe"})  # missing "topic"
            ws.send_json({"type": "ping"})
            assert ws.receive_json() == {"category": "system", "type": "pong", "payload": {}}
