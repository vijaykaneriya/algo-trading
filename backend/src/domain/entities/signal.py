"""
domain/entities/signal.py

Pure business entities for strategy output.

No framework dependencies — every strategy (present and future) produces
these types, and StrategyManager/SignalEngine only ever deal in these
types. This is the stable contract that lets strategies and their
consumers evolve independently of each other.
"""

from dataclasses import dataclass
from datetime import datetime
from enum import Enum

from src.domain.entities.interval import CandleInterval


class SignalType(str, Enum):
    """The only three outcomes a strategy is allowed to produce."""

    BUY_CALL = "BUY_CALL"
    BUY_PUT = "BUY_PUT"
    HOLD = "HOLD"


@dataclass(frozen=True, slots=True)
class Signal:
    """
    A single trading signal produced by a strategy for one candle.

    This is a *signal*, not an order — nothing in this step consumes it to
    place a trade. `reason` lists each condition that drove the decision
    (e.g. ["EMA Bullish Crossover", "RSI > 55"]) so the signal is
    self-explanatory without re-deriving it from raw indicator values.
    """

    signal_type: SignalType
    symbol: str
    timeframe: CandleInterval
    timestamp: datetime
    reason: list[str]


@dataclass(frozen=True, slots=True)
class StrategyResult:
    """
    Pairs a Signal with the name of the strategy that produced it.

    StrategyManager returns a list of these when running multiple
    strategies against one candle, so callers can attribute each signal
    without the manager (or the caller) knowing any strategy's internals.
    """

    strategy_name: str
    signal: Signal
