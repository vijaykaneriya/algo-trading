"""
services/indicator_service.py

IndicatorService — the single, reusable interface for calculating
technical indicators from historical candles. Every strategy built in
later steps will consume indicator values through this service instead
of implementing indicator math itself.

Why this design?
  - Dependency Inversion: each public method builds a concrete
    IndicatorCalculator and runs it through the same private `_run()`
    pipeline, which only knows the IndicatorCalculator abstraction
    (domain/interfaces/indicator_calculator.py). Adding a new indicator
    means adding one calculator class in services/indicators/ and one
    thin wrapper method here — `_run()` never changes.
  - Single Responsibility: this service only validates and executes.
    All indicator math lives in services/indicators/*.py.
  - Consistent, centralised validation: "insufficient candle data" and
    "invalid period" are checked once, in one place, for every indicator.

What this service does NOT do:
  - No candle retrieval (that's HistoricalDataService's job)
  - No strategy logic, no trading, no Dhan API calls
"""

from collections.abc import Callable
from typing import TypeVar

from loguru import logger

from src.core.exceptions import ValidationError
from src.domain.entities.candle import Candle
from src.domain.entities.indicator import IndicatorPoint, MACDPoint
from src.domain.interfaces.indicator_calculator import IndicatorCalculator
from src.services.indicators.atr import ATRCalculator
from src.services.indicators.ema import EMACalculator
from src.services.indicators.macd import MACDCalculator
from src.services.indicators.rsi import RSICalculator
from src.services.indicators.sma import SMACalculator
from src.services.indicators.vwap import VWAPCalculator

TResult = TypeVar("TResult")


class IndicatorService:
    """Calculates technical indicators over an already-downloaded candle series."""

    def calculate_sma(self, candles: list[Candle], period: int = 20) -> list[IndicatorPoint]:
        return self._run(lambda: SMACalculator(period), candles)

    def calculate_ema(self, candles: list[Candle], period: int = 21) -> list[IndicatorPoint]:
        return self._run(lambda: EMACalculator(period), candles)

    def calculate_rsi(self, candles: list[Candle], period: int = 14) -> list[IndicatorPoint]:
        return self._run(lambda: RSICalculator(period), candles)

    def calculate_atr(self, candles: list[Candle], period: int = 14) -> list[IndicatorPoint]:
        return self._run(lambda: ATRCalculator(period), candles)

    def calculate_vwap(self, candles: list[Candle]) -> list[IndicatorPoint]:
        return self._run(lambda: VWAPCalculator(), candles)

    def calculate_macd(
        self,
        candles: list[Candle],
        fast_period: int = 12,
        slow_period: int = 26,
        signal_period: int = 9,
    ) -> list[MACDPoint]:
        return self._run(
            lambda: MACDCalculator(fast_period, slow_period, signal_period), candles
        )

    def _run(
        self,
        factory: Callable[[], IndicatorCalculator[TResult]],
        candles: list[Candle],
    ) -> list[TResult]:
        try:
            calculator = factory()
            required = calculator.min_periods()
        except ValueError as exc:
            logger.error(f"IndicatorService: invalid parameters | error={exc}")
            raise ValidationError(str(exc)) from exc

        if len(candles) < required:
            message = (
                f"{calculator.name}: insufficient candle data — "
                f"need at least {required} candles, got {len(candles)}"
            )
            logger.warning(f"IndicatorService: {message}")
            raise ValidationError(message)

        logger.debug(f"IndicatorService: calculating {calculator.name} over {len(candles)} candles")
        result = calculator.calculate(candles)
        logger.debug(f"IndicatorService: {calculator.name} produced {len(result)} point(s)")
        return result
