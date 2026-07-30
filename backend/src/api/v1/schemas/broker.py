"""
api/v1/schemas/broker.py

Pydantic v2 schemas for the Broker Simulator API.
"""

from datetime import datetime

from pydantic import BaseModel

from src.domain.entities.order import Order, OrderSide, OrderStatus, OrderType
from src.domain.entities.position import ExitReason, OptionType, Position, PositionStatus
from src.domain.entities.trade import Trade
from src.domain.entities.trading_mode import TradingMode
from src.domain.entities.wallet import WalletSnapshot


class WalletResponse(BaseModel):
    initial_capital: float
    current_balance: float
    available_margin: float
    blocked_margin: float
    realised_profit: float
    unrealised_profit: float
    total_charges: float
    net_worth: float

    @classmethod
    def from_domain(cls, wallet: WalletSnapshot) -> "WalletResponse":
        return cls(
            initial_capital=wallet.initial_capital,
            current_balance=wallet.current_balance,
            available_margin=wallet.available_margin,
            blocked_margin=wallet.blocked_margin,
            realised_profit=wallet.realised_profit,
            unrealised_profit=wallet.unrealised_profit,
            total_charges=wallet.total_charges,
            net_worth=wallet.net_worth,
        )


class PositionResponse(BaseModel):
    symbol: str
    strategy_name: str
    option_type: OptionType | None
    expiry: str | None
    strike_price: float | None
    quantity: int
    entry_price: float
    current_price: float
    average_price: float
    current_pnl: float
    entry_time: datetime
    status: PositionStatus
    target_price: float
    stop_loss_price: float
    trailing_stop_price: float | None

    @classmethod
    def from_domain(cls, position: Position) -> "PositionResponse":
        return cls(
            symbol=position.symbol,
            strategy_name=position.strategy_name,
            option_type=position.option_type,
            expiry=position.expiry,
            strike_price=position.strike_price,
            quantity=position.quantity,
            entry_price=position.entry_price,
            current_price=position.current_price,
            average_price=position.average_price,
            current_pnl=position.current_pnl,
            entry_time=position.entry_time,
            status=position.status,
            target_price=position.target_price,
            stop_loss_price=position.stop_loss_price,
            trailing_stop_price=position.trailing_stop_price,
        )


class OrderResponse(BaseModel):
    order_id: str
    symbol: str
    side: OrderSide
    order_type: OrderType
    quantity: int
    strategy_name: str
    status: OrderStatus
    created_at: datetime
    limit_price: float | None
    filled_price: float | None
    filled_quantity: int | None
    filled_at: datetime | None
    rejection_reason: str | None

    @classmethod
    def from_domain(cls, order: Order) -> "OrderResponse":
        return cls(**{f: getattr(order, f) for f in cls.model_fields})


class TradeResponse(BaseModel):
    trade_id: str
    symbol: str
    strategy_name: str
    option_type: OptionType | None
    quantity: int
    entry_price: float
    exit_price: float
    entry_time: datetime
    exit_time: datetime
    exit_reason: ExitReason
    gross_pnl: float
    charges: float
    net_pnl: float
    duration_seconds: float

    @classmethod
    def from_domain(cls, trade: Trade) -> "TradeResponse":
        return cls(
            trade_id=trade.trade_id,
            symbol=trade.symbol,
            strategy_name=trade.strategy_name,
            option_type=trade.option_type,
            quantity=trade.quantity,
            entry_price=trade.entry_price,
            exit_price=trade.exit_price,
            entry_time=trade.entry_time,
            exit_time=trade.exit_time,
            exit_reason=trade.exit_reason,
            gross_pnl=trade.gross_pnl,
            charges=trade.charges,
            net_pnl=trade.net_pnl,
            duration_seconds=trade.duration.total_seconds(),
        )


class PnLResponse(BaseModel):
    realised_pnl: float
    unrealised_pnl: float
    total_charges: float
    net_pnl: float
    trade_count: int
    winning_trades: int
    losing_trades: int
    win_rate_percent: float


class StatusResponse(BaseModel):
    status: str
    is_active: bool
    mode: TradingMode


class ChangeModeRequest(BaseModel):
    mode: TradingMode
