"""
domain/interfaces/strategy.py

Base contract every trading strategy must implement — the Strategy design
pattern applied to signal generation.

StrategyManager (services/strategy_manager.py) depends only on this
abstraction; it never imports a concrete strategy class. Adding a new
strategy (EMA, RSI, MACD, VWAP, SuperTrend, Breakout, ...) later means
writing one new class that implements this interface and registering an
instance with StrategyManager — nothing else in the system changes
(Open/Closed Principle).

Strategies are pure decision functions over candle data:
  - No Dhan API calls
  - No database access
  - No order placement / trading side effects
The only side effect a strategy may have is its own internal state
(e.g. a rolling window of recent candles for computing an indicator).
"""

from abc import ABC, abstractmethod

from src.domain.entities.candle import Candle
from src.domain.entities.signal import Signal


class Strategy(ABC):
    """
    Abstract base class for all trading strategies.

    Lifecycle:
        initialize()                     — called once, when registered with a StrategyManager
        on_new_candle(candle) -> Signal  — called for every new candle
        reset()                          — called to clear internal state (e.g. before a backtest re-run)
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """Unique, human-readable strategy name (e.g. 'EMA_Crossover')."""
        raise NotImplementedError

    @abstractmethod
    def initialize(self) -> None:
        """Prepare internal state before the first candle arrives."""
        raise NotImplementedError

    @abstractmethod
    def on_new_candle(self, candle: Candle) -> Signal:
        """
        Evaluate the strategy against one new candle and return a Signal.

        Must always return exactly one Signal (see SignalType for the
        possible values) — never
        None. A strategy with "no opinion" on this candle returns HOLD;
        that is what HOLD means.
        """
        raise NotImplementedError

    @abstractmethod
    def reset(self) -> None:
        """Clear all internal state, as if the strategy had just been created."""
        raise NotImplementedError
