"""
domain/entities/position.py

Pure position entities.

This engine only ever BUYS options (BUY_CALL / BUY_PUT signals both mean
"pay premium, hope it rises") — there is no short/write side. That means
P&L direction is identical for CALL and PUT positions: profit when
current_price rises above entry_price. option_type is descriptive only,
never used to flip a sign anywhere in this module.

Target/stop-loss/trailing-stop prices live on Position (not just the
Order that opened it) because PaperBroker.update_market_price() needs to
re-check them on every price tick for the lifetime of the position, long
after the opening order itself is done and immutable.
"""

from dataclasses import dataclass
from datetime import datetime
from enum import Enum


class OptionType(str, Enum):
    CALL = "CE"
    PUT = "PE"


class PositionStatus(str, Enum):
    OPEN = "OPEN"
    CLOSED = "CLOSED"


class ExitReason(str, Enum):
    TARGET = "TARGET"
    STOP_LOSS = "STOP_LOSS"
    TRAILING_STOP = "TRAILING_STOP"
    BREAKEVEN = "BREAKEVEN"  # added in Step 13 (Trade Management Engine) — additive only
    MANUAL = "MANUAL"
    MARKET_CLOSE = "MARKET_CLOSE"
    # Step 13 enhancement additions — additive only. Neither PaperBroker nor
    # DhanBroker branch on which specific ExitReason value they're given
    # (both just store/log/echo it), so new members are safe to add without
    # touching either broker.
    TIME_EXIT = "TIME_EXIT"          # max_trade_duration_minutes reached — distinct from MARKET_CLOSE
    BROKER_EXIT = "BROKER_EXIT"      # position found closed at the broker with no matching local Trade record
    SYSTEM_EXIT = "SYSTEM_EXIT"      # engine forced a close due to an unrecoverable internal error
    EMERGENCY_EXIT = "EMERGENCY_EXIT"  # operator-triggered forced close, bypasses normal state checks


@dataclass(slots=True)
class Position:
    """A virtual position — open or closed. Mutated in place while OPEN."""

    symbol: str
    strategy_name: str
    option_type: OptionType | None
    expiry: str | None
    strike_price: float | None
    quantity: int
    entry_price: float
    current_price: float
    average_price: float
    entry_time: datetime
    status: PositionStatus
    stop_loss_price: float
    target_price: float
    trailing_stop_percent: float
    highest_price_since_entry: float
    exit_price: float | None = None
    exit_time: datetime | None = None
    exit_reason: ExitReason | None = None
    # Position Mark-to-Market Integration additions — the contract's Dhan
    # security_id/exchange_segment, threaded from OrderRequest. Ticks arrive
    # keyed by security_id (see infrastructure/dhan/market_feed/tick_adapter.py),
    # not by `symbol` (the human trading_symbol) — PositionPriceRouter needs
    # this to know which live ticks belong to this position at all, and to
    # subscribe the contract if nothing already has. None for any position
    # opened via a path that doesn't resolve a real contract (e.g. DhanBroker's
    # own construction, unmodified here) — such a position simply never marks
    # to market from a tick, same as every position before this fix.
    security_id: str | None = None
    exchange_segment: str | None = None

    @property
    def current_pnl(self) -> float:
        """Unrealised P&L if OPEN, realised gross P&L if CLOSED — both are (current/exit - entry) * qty."""
        price = self.exit_price if self.status is PositionStatus.CLOSED else self.current_price
        return (price - self.entry_price) * self.quantity

    @property
    def trailing_stop_price(self) -> float | None:
        """
        None until the position has actually moved into profit at some
        point (highest_price_since_entry > entry_price) — otherwise a
        trailing_stop_percent smaller than stop_loss_percent would engage
        immediately on tick one with zero favorable movement, silently
        overriding the wider fixed stop the trader actually intended.
        """
        if self.trailing_stop_percent <= 0:
            return None
        if self.highest_price_since_entry <= self.entry_price:
            return None
        return self.highest_price_since_entry * (1 - self.trailing_stop_percent / 100)

    @property
    def effective_stop_price(self) -> float:
        """The higher (more protective) of the fixed stop-loss and the trailing stop, if any."""
        trailing = self.trailing_stop_price
        if trailing is None:
            return self.stop_loss_price
        return max(self.stop_loss_price, trailing)
