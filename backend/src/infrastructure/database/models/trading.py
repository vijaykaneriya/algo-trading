"""
infrastructure/database/models/trading.py

Core trading-data tables: Strategies, StrategyVersions, Signals, Orders, Positions, Trades.

strategy_name is kept as a plain indexed string on Order/Position/Trade
(matching the existing domain entities' own convention since Step 10)
rather than a required foreign key — those rows must still be writable
for a strategy this database has never seen registered. Signal.strategy_id
IS a real (nullable) foreign key to strategies.id, resolved by name at
write time, giving genuine relational integrity where the data model
naturally supports it without forcing every write through a lookup.

Trades doubles as the "Trade Journal" table — a completed trade already
carries every field the spec's journal asks for (entry, exit, quantity,
average price via entry_price, profit/loss via gross/net_pnl, duration
via entry/exit_time, exit reason, strategy, timestamp); a separate
journal table would just be a duplicate of this one.
"""

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

from src.infrastructure.database.base import Base, SoftDeleteMixin, TimestampMixin, UUIDPrimaryKeyMixin

_JSONType = JSON().with_variant(JSONB(), "postgresql")


class StrategyModel(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "strategies"

    name: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    config: Mapped[dict] = mapped_column(_JSONType, default=dict)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    # Strategy Management (frontend Step 8) — operator-facing metadata and
    # lifecycle state. `status` is the authoritative, operator-controlled
    # state (see domain/entities/strategy_status.py StrategyStatus);
    # `is_active` is kept in sync with it (True whenever status != DISABLED)
    # purely so existing callers of list_active()/is_active still work
    # unchanged. Health is deliberately NOT a column — it's recomputed on
    # every read by StrategyRegistryService, never persisted.
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    category: Mapped[str] = mapped_column(String(50), default="general", server_default="general")
    version: Mapped[str] = mapped_column(String(20), default="1.0.0", server_default="1.0.0")
    owner: Mapped[str | None] = mapped_column(String(100), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="INITIALIZING", server_default="INITIALIZING", index=True)

    # Strategy Builder Framework (Step S1) — deliberately a SEPARATE JSON
    # column from `config`, not folded into it. StrategyRegistryService.
    # update_config() overwrites the whole `config` column with only
    # StrategyConfig's 7 known fields (StrategyConfig.to_dict() drops
    # anything else) — storing the builder's rule composition there would
    # let the existing, unchanged Configuration tab silently destroy it.
    # `builder_definition IS NOT NULL` doubles as "this row was authored
    # by the builder" — no separate boolean flag needed. `builder_status`
    # is the authoring lifecycle (DRAFT/VALIDATED/READY/PUBLISHED/
    # PAPER_TRADING/PAUSED/ARCHIVED/DEPRECATED) and is intentionally NOT
    # the same column as `status` (StrategyStatus), which stays owned
    # entirely by the existing enable/disable/pause/resume routes.
    builder_definition: Mapped[dict | None] = mapped_column(_JSONType, nullable=True, default=None)
    builder_status: Mapped[str] = mapped_column(String(20), default="DRAFT", server_default="DRAFT", index=True)

    signals: Mapped[list["SignalModel"]] = relationship(back_populates="strategy")
    decisions: Mapped[list["DecisionModel"]] = relationship(back_populates="strategy")
    versions: Mapped[list["StrategyVersionModel"]] = relationship(back_populates="strategy", cascade="all, delete-orphan")


class StrategyVersionModel(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """
    Strategy Builder Framework (Step S1) — an immutable snapshot of a
    strategy's `builder_definition` at the moment Create Version / Publish
    Version was called. `strategies.version` remains the single mutable
    "current version label" column (unchanged); this table is what makes
    Compare/Restore/Rollback possible, which a plain string column can't
    support on its own.
    """

    __tablename__ = "strategy_versions"

    strategy_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("strategies.id", ondelete="CASCADE"), index=True)
    version: Mapped[str] = mapped_column(String(20))
    definition_snapshot: Mapped[dict] = mapped_column(_JSONType, default=dict)
    builder_status_at_snapshot: Mapped[str] = mapped_column(String(20))
    change_note: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_by: Mapped[str | None] = mapped_column(String(100), nullable=True)

    strategy: Mapped["StrategyModel"] = relationship(back_populates="versions")


class SignalModel(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "signals"
    __table_args__ = (Index("ix_signals_symbol_candle_ts", "symbol", "candle_timestamp"),)

    strategy_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("strategies.id", ondelete="SET NULL"), nullable=True, index=True
    )
    strategy_name: Mapped[str] = mapped_column(String(100), index=True)
    symbol: Mapped[str] = mapped_column(String(50), index=True)
    timeframe: Mapped[str] = mapped_column(String(10))
    signal_type: Mapped[str] = mapped_column(String(20), index=True)
    reason: Mapped[list] = mapped_column(_JSONType, default=list)
    candle_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)

    strategy: Mapped["StrategyModel | None"] = relationship(back_populates="signals")


class DecisionModel(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """
    Paper Trading Readiness addition — the real, persisted outcome of
    every DecisionEngine.evaluate() call (APPROVED/REJECTED/WAIT/HOLD,
    including validation failures), from both of its real callers
    (DecisionMonitor's live path and the manual POST /decision/evaluate
    route). Distinct from DecisionCache (services/decision_cache.py),
    which is an in-memory-only cooldown/dedup mechanism unrelated to this
    permanent audit trail — same "recomputed state vs persisted record"
    split as StrategyHealth vs StrategyStatus elsewhere in this codebase.
    """

    __tablename__ = "decisions"
    __table_args__ = (Index("ix_decisions_symbol_decision_ts", "symbol", "decision_timestamp"),)

    strategy_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("strategies.id", ondelete="SET NULL"), nullable=True, index=True
    )
    strategy_name: Mapped[str] = mapped_column(String(100), index=True)
    symbol: Mapped[str] = mapped_column(String(50), index=True)
    underlying: Mapped[str] = mapped_column(String(50), index=True)
    signal_type: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20), index=True)
    confidence_score: Mapped[float] = mapped_column(Float, default=0.0)
    context_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    scanner_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    reasons: Mapped[list] = mapped_column(_JSONType, default=list)
    decision_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)

    strategy: Mapped["StrategyModel | None"] = relationship(back_populates="decisions")


class OrderModel(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "orders"
    __table_args__ = (Index("ix_orders_symbol_status", "symbol", "status"),)

    broker_order_id: Mapped[str] = mapped_column(String(64), index=True)
    symbol: Mapped[str] = mapped_column(String(50), index=True)
    side: Mapped[str] = mapped_column(String(10))
    order_type: Mapped[str] = mapped_column(String(10))
    quantity: Mapped[int] = mapped_column(Integer)
    strategy_name: Mapped[str] = mapped_column(String(100), index=True)
    strategy_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("strategies.id", ondelete="SET NULL"), nullable=True, index=True
    )
    decision_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("decisions.id", ondelete="SET NULL"), nullable=True, index=True
    )  # not populated yet — see PersistenceService.record_order()'s own docstring for why
    status: Mapped[str] = mapped_column(String(20), index=True)
    limit_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    filled_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    filled_quantity: Mapped[int | None] = mapped_column(Integer, nullable=True)
    filled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    rejection_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    placed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class PositionModel(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "positions"
    __table_args__ = (Index("ix_positions_symbol_status", "symbol", "status"),)

    symbol: Mapped[str] = mapped_column(String(50), index=True)
    strategy_name: Mapped[str] = mapped_column(String(100), index=True)
    option_type: Mapped[str | None] = mapped_column(String(5), nullable=True)
    quantity: Mapped[int] = mapped_column(Integer)
    entry_price: Mapped[float] = mapped_column(Float)
    exit_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    status: Mapped[str] = mapped_column(String(20), index=True)
    entry_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    exit_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class TradeModel(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "trades"
    __table_args__ = (Index("ix_trades_symbol_exit_time", "symbol", "exit_time"),)

    trade_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    symbol: Mapped[str] = mapped_column(String(50), index=True)
    strategy_name: Mapped[str] = mapped_column(String(100), index=True)
    option_type: Mapped[str | None] = mapped_column(String(5), nullable=True)
    quantity: Mapped[int] = mapped_column(Integer)
    entry_price: Mapped[float] = mapped_column(Float)
    exit_price: Mapped[float] = mapped_column(Float)
    entry_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    exit_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    exit_reason: Mapped[str] = mapped_column(String(30), index=True)
    gross_pnl: Mapped[float] = mapped_column(Float)
    charges: Mapped[float] = mapped_column(Float)
    net_pnl: Mapped[float] = mapped_column(Float)
