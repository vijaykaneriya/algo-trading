"""
domain/interfaces/indicator_calculator.py

Base contract every indicator calculator must implement.

IndicatorService (services/indicator_service.py) depends only on this
abstraction — it never imports a concrete calculator's math. Adding a new
indicator later (Bollinger Bands, Stochastic, ADX, ...) means writing one
new IndicatorCalculator subclass in services/indicators/ and one thin
wrapper method on IndicatorService; the validation/error-handling
machinery in IndicatorService never changes (Open/Closed Principle).

Generic over TResult because different indicators return different point
shapes: single-value indicators (SMA/EMA/RSI/ATR/VWAP) return
list[IndicatorPoint], while MACD returns list[MACDPoint].
"""

from abc import ABC, abstractmethod
from typing import Generic, TypeVar

from src.domain.entities.candle import Candle

TResult = TypeVar("TResult")


class IndicatorCalculator(ABC, Generic[TResult]):
    """Abstract base for a single technical indicator's calculation logic."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Unique indicator name for this configuration (e.g. 'EMA_9')."""
        raise NotImplementedError

    @abstractmethod
    def min_periods(self) -> int:
        """Minimum number of candles required to produce at least one result."""
        raise NotImplementedError

    @abstractmethod
    def calculate(self, candles: list[Candle]) -> list[TResult]:
        """
        Compute the indicator over an ordered (oldest → newest) candle series.

        Returns one result per candle for which a value can be computed —
        shorter than `candles` for any indicator with a warm-up period.
        Callers are expected to have already checked len(candles) against
        min_periods(); implementations assume that precondition holds.
        """
        raise NotImplementedError
