"""
domain/entities/tick.py

Pure business entity representing a single live trade tick.

No framework dependencies, no Dhan-specific fields (binary offsets, packet
codes, ...) — those live in infrastructure/dhan/market_feed/. CandleBuilder
and anything else in the domain/service layers only ever see this shape,
via infrastructure/dhan/market_feed/tick_adapter.py.
"""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class Tick:
    """
    One live trade update for an instrument.

    Attributes:
        symbol: Dhan securityId (same convention used across the app).
        exchange: Dhan exchange segment, e.g. 'NSE_EQ', 'IDX_I'.
        price: Last traded price for this tick.
        volume: Traded quantity for THIS specific tick — 0 if unknown
            (Dhan's Ticker-mode packets carry no quantity; subscribe in
            'quote' or 'full' mode for real per-tick volume).
        timestamp: Last traded time (must be timezone-aware).
    """

    symbol: str
    exchange: str
    price: float
    volume: float
    timestamp: datetime

    def __post_init__(self) -> None:
        if not self.symbol:
            raise ValueError("Tick.symbol must not be empty")
        if self.price <= 0:
            raise ValueError(f"Tick.price must be positive, got {self.price}")
        if self.volume < 0:
            raise ValueError(f"Tick.volume must not be negative, got {self.volume}")
        if self.timestamp.tzinfo is None:
            raise ValueError("Tick.timestamp must be timezone-aware")
