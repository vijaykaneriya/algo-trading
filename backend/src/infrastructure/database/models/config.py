"""
infrastructure/database/models/config.py

Operational config/session tables: ApplicationConfig, BrokerConfig,
TradingSession, MarketSession.

ApplicationConfigModel is a generic key/value store (key unique, value
JSON) — the persisted counterpart to the in-memory RiskManagerConfig /
TradeManagementConfig objects those (unmodifiable) engines already hold;
this table is what a future step could read at startup to seed them,
without this step needing to touch either engine to wire that up.
"""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, Integer, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import JSON

from src.infrastructure.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

_JSONType = JSON().with_variant(JSONB(), "postgresql")


class ApplicationConfigModel(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "application_config"

    key: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    value: Mapped[dict] = mapped_column(_JSONType)
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)


class BrokerConfigModel(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "broker_config"

    mode: Mapped[str] = mapped_column(String(10), unique=True, index=True)  # one row per mode
    dry_run: Mapped[bool] = mapped_column(Boolean, default=True)
    product_type: Mapped[str | None] = mapped_column(String(20), nullable=True)
    max_order_quantity: Mapped[int | None] = mapped_column(Integer, nullable=True)
    settings: Mapped[dict] = mapped_column(_JSONType, default=dict)


class TradingSessionModel(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "trading_sessions"

    mode: Mapped[str] = mapped_column(String(10), index=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    initial_capital: Mapped[float | None] = mapped_column(Float, nullable=True)
    final_capital: Mapped[float | None] = mapped_column(Float, nullable=True)


class MarketSessionModel(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "market_sessions"

    session_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), unique=True, index=True)
    open_time: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    close_time: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    is_trading_day: Mapped[bool] = mapped_column(Boolean, default=True)
