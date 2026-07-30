"""
infrastructure/database/models/user.py

UserModel — the `users` table. `hashed_password` never leaves this
layer: UserRepository/AuthService are the only things that read it (to
verify a login attempt), and no schema in api/v1/schemas/auth.py ever
includes it — see UserResponse.

`roles` is stored as a JSON list of role-value strings (same
_JSONType pattern as StrategyModel.config in trading.py — plain JSON on
SQLite for tests, JSONB on PostgreSQL) rather than a comma-separated
string, since Role values themselves are already lowercase-hyphenated
and won't collide with a delimiter the way some other CSV-stored fields
in this codebase have to worry about — JSON is simply the more direct
fit for "a small list of strings" than inventing a delimiter convention.
"""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import JSON

from src.infrastructure.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

_JSONType = JSON().with_variant(JSONB(), "postgresql")


class UserModel(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "users"

    username: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255))
    display_name: Mapped[str] = mapped_column(String(150))
    roles: Mapped[list[str]] = mapped_column(_JSONType, default=list)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
