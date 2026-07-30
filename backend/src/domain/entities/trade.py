"""
domain/entities/trade.py

Trade — the permanent trade-book record of one completed (opened AND
closed) position. Immutable: once written, a trade is history.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta

from src.domain.entities.position import ExitReason, OptionType


@dataclass(frozen=True, slots=True)
class Trade:
    """One completed round-trip: entry to exit."""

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

    @property
    def net_pnl(self) -> float:
        return self.gross_pnl - self.charges

    @property
    def duration(self) -> timedelta:
        return self.exit_time - self.entry_time
