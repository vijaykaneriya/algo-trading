"""tests/unit/test_auth_service.py — AuthService against an in-memory SQLite database (see conftest.py)."""

import pytest

from src.core.exceptions import AuthenticationError
from src.core.security import decode_access_token
from src.domain.entities.user import Role
from src.services.auth_service import AuthService

SECRET = "test-secret-key"
ALGORITHM = "HS256"


@pytest.fixture
def auth_service(session_factory) -> AuthService:
    return AuthService(
        session_factory, jwt_secret_key=SECRET, jwt_algorithm=ALGORITHM, jwt_access_token_expire_minutes=30
    )


class TestCreateUser:
    async def test_create_user_returns_a_domain_user_with_no_password_field(self, auth_service: AuthService):
        user = await auth_service.create_user(
            username="jdoe", email="jdoe@example.com", password="hunter22", display_name="Jane Doe", roles=(Role.TRADER,)
        )
        assert user.username == "jdoe"
        assert user.email == "jdoe@example.com"
        assert user.roles == (Role.TRADER,)
        assert user.is_active is True
        assert not hasattr(user, "hashed_password")
        assert not hasattr(user, "password")

    async def test_create_user_defaults_to_viewer_role(self, auth_service: AuthService):
        user = await auth_service.create_user(username="a", email="a@a.com", password="hunter22", display_name="A")
        assert user.roles == (Role.VIEWER,)


class TestLogin:
    async def test_login_succeeds_with_correct_username_and_password(self, auth_service: AuthService):
        await auth_service.create_user(username="jdoe", email="jdoe@example.com", password="hunter22", display_name="Jane Doe")
        token, expires_at, user = await auth_service.login("jdoe", "hunter22")
        assert user.username == "jdoe"
        assert expires_at is not None
        payload = decode_access_token(token, secret_key=SECRET, algorithm=ALGORITHM)
        assert payload["sub"] == user.id

    async def test_login_succeeds_with_email_instead_of_username(self, auth_service: AuthService):
        await auth_service.create_user(username="jdoe", email="jdoe@example.com", password="hunter22", display_name="Jane Doe")
        _, _, user = await auth_service.login("jdoe@example.com", "hunter22")
        assert user.username == "jdoe"

    async def test_login_raises_authentication_error_for_unknown_user(self, auth_service: AuthService):
        with pytest.raises(AuthenticationError):
            await auth_service.login("nobody", "hunter22")

    async def test_login_raises_authentication_error_for_wrong_password(self, auth_service: AuthService):
        await auth_service.create_user(username="jdoe", email="jdoe@example.com", password="hunter22", display_name="Jane Doe")
        with pytest.raises(AuthenticationError):
            await auth_service.login("jdoe", "wrong-password")

    async def test_login_and_wrong_password_error_message_does_not_reveal_which_field_was_wrong(
        self, auth_service: AuthService
    ):
        await auth_service.create_user(username="jdoe", email="jdoe@example.com", password="hunter22", display_name="Jane Doe")
        unknown_user_message = None
        wrong_password_message = None
        try:
            await auth_service.login("nobody", "hunter22")
        except AuthenticationError as exc:
            unknown_user_message = exc.message
        try:
            await auth_service.login("jdoe", "wrong-password")
        except AuthenticationError as exc:
            wrong_password_message = exc.message
        assert unknown_user_message == wrong_password_message

    async def test_login_updates_last_login_at(self, auth_service: AuthService, session_factory):
        created = await auth_service.create_user(
            username="jdoe", email="jdoe@example.com", password="hunter22", display_name="Jane Doe"
        )
        assert created.last_login_at is None
        _, _, user = await auth_service.login("jdoe", "hunter22")
        assert user.last_login_at is not None

    async def test_login_raises_for_an_inactive_user(self, auth_service: AuthService, session_factory):
        from src.infrastructure.database.unit_of_work import UnitOfWork

        await auth_service.create_user(username="jdoe", email="jdoe@example.com", password="hunter22", display_name="Jane Doe")
        async with UnitOfWork(session_factory) as uow:
            model = await uow.users.get_by_username("jdoe")
            model.is_active = False

        with pytest.raises(AuthenticationError):
            await auth_service.login("jdoe", "hunter22")


class TestGetCurrentUser:
    async def test_get_current_user_returns_the_user_for_a_valid_token(self, auth_service: AuthService):
        await auth_service.create_user(username="jdoe", email="jdoe@example.com", password="hunter22", display_name="Jane Doe")
        token, _, _ = await auth_service.login("jdoe", "hunter22")
        user = await auth_service.get_current_user(token)
        assert user.username == "jdoe"

    async def test_get_current_user_raises_for_an_invalid_token(self, auth_service: AuthService):
        with pytest.raises(AuthenticationError):
            await auth_service.get_current_user("not-a-real-token")

    async def test_get_current_user_raises_once_the_user_is_deactivated_even_with_a_still_valid_token(
        self, auth_service: AuthService, session_factory
    ):
        """A token issued while the account was active must stop working the moment the account is deactivated — not just once the token itself expires. This is why get_current_user re-fetches from the database instead of trusting the token's own claims."""
        from src.infrastructure.database.unit_of_work import UnitOfWork

        await auth_service.create_user(username="jdoe", email="jdoe@example.com", password="hunter22", display_name="Jane Doe")
        token, _, _ = await auth_service.login("jdoe", "hunter22")

        async with UnitOfWork(session_factory) as uow:
            model = await uow.users.get_by_username("jdoe")
            model.is_active = False

        with pytest.raises(AuthenticationError):
            await auth_service.get_current_user(token)

    async def test_get_current_user_raises_for_a_token_with_a_malformed_subject_claim(self, auth_service: AuthService):
        from src.core.security import create_access_token

        token, _ = create_access_token(
            subject="not-a-uuid", secret_key=SECRET, algorithm=ALGORITHM, expires_minutes=30
        )
        with pytest.raises(AuthenticationError):
            await auth_service.get_current_user(token)


class TestGetUserById:
    async def test_returns_none_for_a_nonexistent_id(self, auth_service: AuthService):
        import uuid

        assert await auth_service.get_user_by_id(str(uuid.uuid4())) is None

    async def test_returns_none_for_a_malformed_id(self, auth_service: AuthService):
        assert await auth_service.get_user_by_id("not-a-uuid") is None
