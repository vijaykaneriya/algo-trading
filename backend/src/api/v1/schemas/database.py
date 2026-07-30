"""
api/v1/schemas/database.py

Pydantic v2 schemas for the /db/*, /audit/logs, and *-history endpoints.
"""

from datetime import datetime

from pydantic import BaseModel

from src.infrastructure.database.models.audit import AuditLogModel
from src.infrastructure.database.models.trading import OrderModel, PositionModel, SignalModel, TradeModel


class HealthResponse(BaseModel):
    healthy: bool
    dialect: str
    error: str | None = None


class StatisticsResponse(BaseModel):
    trades: int
    orders: int
    positions: int
    signals: int
    strategies: int
    risk_events: int
    wallet_snapshots: int


class BackupResponse(BaseModel):
    file: str
    size_bytes: int
    created_at: str


class RestoreRequest(BaseModel):
    filename: str


class RestoreResponse(BaseModel):
    file: str
    restored_at: str


class AuditLogResponse(BaseModel):
    id: str
    timestamp: datetime
    action: str
    entity_type: str
    entity_id: str | None
    actor: str
    details: dict

    @classmethod
    def from_model(cls, row: AuditLogModel) -> "AuditLogResponse":
        return cls(
            id=str(row.id), timestamp=row.timestamp, action=row.action, entity_type=row.entity_type,
            entity_id=row.entity_id, actor=row.actor, details=row.details,
        )


class TradeHistoryResponse(BaseModel):
    id: str
    trade_id: str
    symbol: str
    strategy_name: str
    quantity: int
    entry_price: float
    exit_price: float
    entry_time: datetime
    exit_time: datetime
    exit_reason: str
    net_pnl: float

    @classmethod
    def from_model(cls, row: TradeModel) -> "TradeHistoryResponse":
        return cls(
            id=str(row.id), trade_id=row.trade_id, symbol=row.symbol, strategy_name=row.strategy_name,
            quantity=row.quantity, entry_price=row.entry_price, exit_price=row.exit_price,
            entry_time=row.entry_time, exit_time=row.exit_time, exit_reason=row.exit_reason, net_pnl=row.net_pnl,
        )


class OrderHistoryResponse(BaseModel):
    id: str
    broker_order_id: str
    symbol: str
    side: str
    status: str
    quantity: int
    filled_price: float | None
    placed_at: datetime

    @classmethod
    def from_model(cls, row: OrderModel) -> "OrderHistoryResponse":
        return cls(
            id=str(row.id), broker_order_id=row.broker_order_id, symbol=row.symbol, side=row.side,
            status=row.status, quantity=row.quantity, filled_price=row.filled_price, placed_at=row.placed_at,
        )


class PositionHistoryResponse(BaseModel):
    id: str
    symbol: str
    strategy_name: str
    quantity: int
    entry_price: float
    exit_price: float | None
    status: str
    entry_time: datetime
    exit_time: datetime | None

    @classmethod
    def from_model(cls, row: PositionModel) -> "PositionHistoryResponse":
        return cls(
            id=str(row.id), symbol=row.symbol, strategy_name=row.strategy_name, quantity=row.quantity,
            entry_price=row.entry_price, exit_price=row.exit_price, status=row.status,
            entry_time=row.entry_time, exit_time=row.exit_time,
        )


class SignalHistoryResponse(BaseModel):
    id: str
    symbol: str
    strategy_name: str
    timeframe: str
    signal_type: str
    reason: list
    candle_timestamp: datetime

    @classmethod
    def from_model(cls, row: SignalModel) -> "SignalHistoryResponse":
        return cls(
            id=str(row.id), symbol=row.symbol, strategy_name=row.strategy_name, timeframe=row.timeframe,
            signal_type=row.signal_type, reason=row.reason, candle_timestamp=row.candle_timestamp,
        )
