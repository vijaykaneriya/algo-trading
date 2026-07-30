"""
infrastructure/database/models/audit.py

AuditLogModel: business-action trail (order placed, risk violation,
signal generated, trade entry/exit, config change, ...) — compliance and
"what happened and why" reconstruction.

SystemLogModel: technical error/warning trail — separate from AuditLog
because it has a different consumer (an engineer debugging a crash, not
an operator reviewing trading decisions) and a different volume profile;
merging them would make both harder to query at scale.

Neither uses TimestampMixin's updated_at — log rows are immutable once
written, so only a single `timestamp` (defaulted server/application-side
to UTC now) makes sense; there is nothing to "update."
"""

from datetime import datetime, timezone

from sqlalchemy import DateTime, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import JSON

from src.infrastructure.database.base import Base, UUIDPrimaryKeyMixin

_JSONType = JSON().with_variant(JSONB(), "postgresql")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class AuditLogModel(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "audit_logs"

    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, default=_utcnow)
    action: Mapped[str] = mapped_column(String(50), index=True)
    entity_type: Mapped[str] = mapped_column(String(50), index=True)
    entity_id: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    actor: Mapped[str] = mapped_column(String(100), default="system")
    details: Mapped[dict] = mapped_column(_JSONType, default=dict)


class SystemLogModel(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "system_logs"

    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, default=_utcnow)
    level: Mapped[str] = mapped_column(String(10), index=True)
    message: Mapped[str] = mapped_column(String(2000))
    module: Mapped[str | None] = mapped_column(String(100), nullable=True)
    details: Mapped[dict] = mapped_column(_JSONType, default=dict)
