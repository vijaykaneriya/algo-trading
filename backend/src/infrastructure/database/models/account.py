"""
infrastructure/database/models/account.py

Account-state tables: Wallet snapshots and Risk events.

WalletSnapshotModel is an append-only time series (one row per snapshot
taken, e.g. on every trade close) rather than a single mutable row —
that's what "load wallet state" on recovery actually needs: the most
recent snapshot, found by ORDER BY snapshot_at DESC LIMIT 1, plus the
full history for reporting.
"""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from src.infrastructure.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class WalletSnapshotModel(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "wallet_snapshots"
    __table_args__ = (Index("ix_wallet_snapshots_mode_time", "mode", "snapshot_at"),)

    mode: Mapped[str] = mapped_column(String(10), index=True)  # PAPER | LIVE
    initial_capital: Mapped[float] = mapped_column(Float)
    current_balance: Mapped[float] = mapped_column(Float)
    available_margin: Mapped[float] = mapped_column(Float)
    blocked_margin: Mapped[float] = mapped_column(Float)
    realised_profit: Mapped[float] = mapped_column(Float)
    unrealised_profit: Mapped[float] = mapped_column(Float)
    total_charges: Mapped[float] = mapped_column(Float)
    net_worth: Mapped[float] = mapped_column(Float)
    snapshot_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class RiskEventModel(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "risk_events"
    __table_args__ = (Index("ix_risk_events_symbol_time", "symbol", "occurred_at"),)

    symbol: Mapped[str] = mapped_column(String(50), index=True)
    strategy_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    rule: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    allowed: Mapped[bool] = mapped_column(Boolean, index=True)
    reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
