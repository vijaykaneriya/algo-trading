"""
api/v1/schemas/auth.py

Pydantic v2 schemas for the Authentication API. UserResponse is the one
place a User ever gets serialized — it has no hashed_password field, and
never will (see AuthService's docstring on why nothing above it even
holds one).
"""

from pydantic import BaseModel, Field, field_validator

from src.core.security import BCRYPT_MAX_PASSWORD_BYTES
from src.domain.entities.user import Role, User


class LoginRequest(BaseModel):
    username_or_email: str = Field(min_length=1, max_length=255)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("password")
    @classmethod
    def _password_within_bcrypt_limit(cls, value: str) -> str:
        if len(value.encode("utf-8")) > BCRYPT_MAX_PASSWORD_BYTES:
            raise ValueError(f"Password must be at most {BCRYPT_MAX_PASSWORD_BYTES} bytes.")
        return value


class UserResponse(BaseModel):
    id: str
    username: str
    email: str
    display_name: str
    roles: list[Role]
    is_active: bool

    @classmethod
    def from_domain(cls, user: User) -> "UserResponse":
        return cls(
            id=user.id,
            username=user.username,
            email=user.email,
            display_name=user.display_name,
            roles=list(user.roles),
            is_active=user.is_active,
        )


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int = Field(description="Seconds until the access token expires.")
    user: UserResponse


class LogoutResponse(BaseModel):
    message: str = "Logged out successfully."
