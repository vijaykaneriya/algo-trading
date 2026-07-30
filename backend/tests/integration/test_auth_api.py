"""
tests/integration/test_auth_api.py

Exercises the REAL auth_router, schemas, AuthService, and
get_current_user dependency over real HTTP (via FastAPI's TestClient) —
everything except the full create_app() app, which also boots
DhanHttpClient/MarketDataService/the Trading Orchestrator (unrelated to
auth, and would need real external connectivity this sandbox doesn't
have). Instead, a minimal app mounts the same production auth_router
plus one dummy "protected" route gated the exact same way app.py gates
every real router (dependencies=[Depends(get_current_user)] at
include_router) — proving the actual protection mechanism works over
HTTP, not just that AuthService's Python API behaves (that's
test_auth_service.py's job).
"""

import pytest
from fastapi import APIRouter, Depends, FastAPI
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient

from src.api.dependencies.auth import get_auth_service, get_current_user
from src.api.v1.routes.auth import router as auth_router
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

    app.include_router(auth_router, prefix="/api/v1")
    app.dependency_overrides[get_auth_service] = lambda: auth_service

    # Mirrors app.py exactly: router-level dependency, not a change
    # inside the protected route itself.
    protected_router = APIRouter(prefix="/dummy-protected")

    @protected_router.get("/ping")
    async def protected_ping(current_user=Depends(get_current_user)):
        return {"pong": True, "user": current_user.username}

    app.include_router(protected_router, prefix="/api/v1", dependencies=[Depends(get_current_user)])
    return app


@pytest.fixture
def auth_service(session_factory) -> AuthService:
    return AuthService(
        session_factory, jwt_secret_key=SECRET, jwt_algorithm=ALGORITHM, jwt_access_token_expire_minutes=30
    )


@pytest.fixture
def client(auth_service: AuthService) -> TestClient:
    app = _build_app(auth_service)
    app.dependency_overrides[get_auth_service] = lambda: auth_service
    return TestClient(app)


class TestLoginEndpoint:
    async def test_login_with_valid_credentials_returns_a_token_and_the_user(self, client: TestClient, auth_service: AuthService):
        await auth_service.create_user(username="jdoe", email="jdoe@example.com", password="hunter22", display_name="Jane Doe", roles=(Role.TRADER,))

        response = client.post("/api/v1/auth/login", json={"username_or_email": "jdoe", "password": "hunter22"})

        assert response.status_code == 200
        body = response.json()
        assert body["token_type"] == "bearer"
        assert body["access_token"]
        assert body["expires_in"] > 0
        assert body["user"]["username"] == "jdoe"
        assert body["user"]["roles"] == ["trader"]
        assert "hashed_password" not in body["user"]
        assert "password" not in body["user"]

    async def test_login_with_wrong_password_returns_401(self, client: TestClient, auth_service: AuthService):
        await auth_service.create_user(username="jdoe", email="jdoe@example.com", password="hunter22", display_name="Jane Doe")

        response = client.post("/api/v1/auth/login", json={"username_or_email": "jdoe", "password": "wrong"})

        assert response.status_code == 401
        assert "error" in response.json()

    async def test_login_with_unknown_user_returns_401(self, client: TestClient):
        response = client.post("/api/v1/auth/login", json={"username_or_email": "ghost", "password": "hunter22"})
        assert response.status_code == 401

    async def test_login_with_an_oversized_password_returns_422_not_a_server_error(self, client: TestClient):
        response = client.post(
            "/api/v1/auth/login", json={"username_or_email": "jdoe", "password": "a" * 200}
        )
        assert response.status_code == 422

    async def test_login_never_leaks_a_stack_trace_on_failure(self, client: TestClient):
        response = client.post("/api/v1/auth/login", json={"username_or_email": "ghost", "password": "x"})
        body = response.json()
        assert "Traceback" not in str(body)
        assert set(body.keys()) == {"error"}


class TestMeEndpoint:
    async def test_me_without_a_token_returns_401(self, client: TestClient):
        response = client.get("/api/v1/auth/me")
        assert response.status_code == 401

    async def test_me_with_a_valid_token_returns_the_current_user(self, client: TestClient, auth_service: AuthService):
        await auth_service.create_user(username="jdoe", email="jdoe@example.com", password="hunter22", display_name="Jane Doe")
        login = client.post("/api/v1/auth/login", json={"username_or_email": "jdoe", "password": "hunter22"})
        token = login.json()["access_token"]

        response = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})

        assert response.status_code == 200
        assert response.json()["username"] == "jdoe"

    async def test_me_with_a_garbage_token_returns_401_not_500(self, client: TestClient):
        response = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer not-a-real-token"})
        assert response.status_code == 401


class TestLogoutEndpoint:
    async def test_logout_without_a_token_returns_401(self, client: TestClient):
        response = client.post("/api/v1/auth/logout")
        assert response.status_code == 401

    async def test_logout_with_a_valid_token_succeeds(self, client: TestClient, auth_service: AuthService):
        await auth_service.create_user(username="jdoe", email="jdoe@example.com", password="hunter22", display_name="Jane Doe")
        login = client.post("/api/v1/auth/login", json={"username_or_email": "jdoe", "password": "hunter22"})
        token = login.json()["access_token"]

        response = client.post("/api/v1/auth/logout", headers={"Authorization": f"Bearer {token}"})

        assert response.status_code == 200
        assert "message" in response.json()


class TestProtectedRouteGating:
    """The exact mechanism app.py uses for every real router — proven here against a dummy one."""

    async def test_protected_route_without_a_token_returns_401(self, client: TestClient):
        response = client.get("/api/v1/dummy-protected/ping")
        assert response.status_code == 401

    async def test_protected_route_with_a_valid_token_succeeds(self, client: TestClient, auth_service: AuthService):
        await auth_service.create_user(username="jdoe", email="jdoe@example.com", password="hunter22", display_name="Jane Doe")
        login = client.post("/api/v1/auth/login", json={"username_or_email": "jdoe", "password": "hunter22"})
        token = login.json()["access_token"]

        response = client.get("/api/v1/dummy-protected/ping", headers={"Authorization": f"Bearer {token}"})

        assert response.status_code == 200
        assert response.json() == {"pong": True, "user": "jdoe"}

    async def test_protected_route_rejects_a_deactivated_users_token(self, client: TestClient, auth_service: AuthService, session_factory):
        from src.infrastructure.database.unit_of_work import UnitOfWork

        await auth_service.create_user(username="jdoe", email="jdoe@example.com", password="hunter22", display_name="Jane Doe")
        login = client.post("/api/v1/auth/login", json={"username_or_email": "jdoe", "password": "hunter22"})
        token = login.json()["access_token"]

        async with UnitOfWork(session_factory) as uow:
            model = await uow.users.get_by_username("jdoe")
            model.is_active = False

        response = client.get("/api/v1/dummy-protected/ping", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 401
