"""
infrastructure/database/base.py

SQLAlchemy 2.x declarative base + shared column mixins.

Why sqlalchemy.Uuid instead of the Postgres-specific dialect UUID type?
  It's a portable type: renders as native UUID on PostgreSQL (the
  production target) but degrades cleanly on other backends, which is
  what let the test suite for this module run against SQLite in this
  sandbox (no reachable PostgreSQL server here — see the Step 14 summary
  for details) without any code difference from production.

Why store timestamps with DateTime(timezone=True)?
  "Store timestamps in UTC" — a timezone-aware column is what makes that
  enforceable at the type level rather than by convention; every
  application-side datetime passed in is already tz-aware UTC (matching
  the rest of this codebase since Step 5).
"""

import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, Uuid
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Shared declarative base — every ORM model in this package inherits from this."""


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class UUIDPrimaryKeyMixin:
    """Every table uses a UUID primary key, generated application-side."""

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)


class TimestampMixin:
    """created_at / updated_at, both UTC, both maintained automatically."""

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )


class SoftDeleteMixin:
    """deleted_at is None for a live row; repositories filter on this by default."""

    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, default=None)

    @property
    def is_deleted(self) -> bool:
        return self.deleted_at is not None
