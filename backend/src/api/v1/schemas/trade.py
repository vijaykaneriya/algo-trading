"""
api/v1/schemas/trade.py

Pydantic v2 schemas for the Trade Management Engine API.
"""

from datetime import datetime

from pydantic import BaseModel

from src.domain.entities.managed_trade import ManagedTrade, PartialExit
from src.domain.entities.position import OptionType
from src.domain.entities.trade_status import TradeStatus
from src.services.trade_management_engine import ReconcileSummary, TradeStatistics


class PartialExitResponse(BaseModel):
    quantity: int
    price: float
    timestamp: datetime
    pnl: float
    reason: str = ""

    @classmethod
    def from_domain(cls, pe: PartialExit) -> "PartialExitResponse":
        return cls(quantity=pe.quantity, price=pe.price, timestamp=pe.timestamp, pnl=pe.pnl, reason=pe.reason)


class ManagedTradeResponse(BaseModel):
    trade_id: str
    symbol: str
    strategy_name: str
    option_type: OptionType | None
    status: TradeStatus
    original_quantity: int
    remaining_quantity: int
    entry_price: float
    average_price: float
    current_price: float
    stop_loss_price: float
    target_price: float
    trailing_stop_percent: float
    breakeven_triggered: bool
    entry_time: datetime
    exit_time: datetime | None
    partial_exits: list[PartialExitResponse]
    realized_pnl: float
    unrealized_pnl: float
    total_pnl: float
    duration_seconds: float
    open_risk: float
    target_index: int = 0

    @classmethod
    def from_domain(cls, trade: ManagedTrade) -> "ManagedTradeResponse":
        return cls(
            trade_id=trade.trade_id,
            symbol=trade.symbol,
            strategy_name=trade.strategy_name,
            option_type=trade.option_type,
            status=trade.status,
            original_quantity=trade.original_quantity,
            remaining_quantity=trade.remaining_quantity,
            entry_price=trade.entry_price,
            average_price=trade.average_price,
            current_price=trade.current_price,
            stop_loss_price=trade.stop_loss_price,
            target_price=trade.target_price,
            trailing_stop_percent=trade.trailing_stop_percent,
            breakeven_triggered=trade.breakeven_triggered,
            entry_time=trade.entry_time,
            exit_time=trade.exit_time,
            partial_exits=[PartialExitResponse.from_domain(p) for p in trade.partial_exits],
            realized_pnl=trade.realized_pnl,
            unrealized_pnl=trade.unrealized_pnl,
            total_pnl=trade.total_pnl,
            duration_seconds=trade.duration.total_seconds(),
            open_risk=trade.open_risk,
            target_index=trade.target_index,
        )


class ExitTradeRequest(BaseModel):
    trade_id: str
    quantity: int | None = None  # partial exit if set and < remaining_quantity, else full exit


class EmergencyExitRequest(BaseModel):
    trade_id: str


class UpdateStopLossRequest(BaseModel):
    trade_id: str
    strategy: str | None = None       # "FIXED" | "TRAILING" | "BREAKEVEN" — one of strategy or absolute_price is required
    absolute_price: float | None = None


class UpdateTargetRequest(BaseModel):
    trade_id: str
    strategy: str | None = None       # "SINGLE" | "MULTIPLE" | "RISK_REWARD" | "TIME_BASED"
    absolute_price: float | None = None


class ArchiveRequest(BaseModel):
    older_than_seconds: float | None = None


class ArchiveResponse(BaseModel):
    archived_trade_ids: list[str]
    count: int


class ReconcileResponse(BaseModel):
    adopted: list[str]
    closed_externally: list[str]
    discrepancies: list[str]

    @classmethod
    def from_domain(cls, summary: ReconcileSummary) -> "ReconcileResponse":
        return cls(adopted=summary.adopted, closed_externally=summary.closed_externally, discrepancies=summary.discrepancies)


class TradeStatisticsResponse(BaseModel):
    total_trades: int
    winning_trades: int
    losing_trades: int
    win_rate_percent: float
    average_profit: float
    average_loss: float
    profit_factor: float
    largest_win: float
    largest_loss: float
    current_open_risk: float

    @classmethod
    def from_domain(cls, stats: TradeStatistics) -> "TradeStatisticsResponse":
        return cls(**stats.__dict__)
