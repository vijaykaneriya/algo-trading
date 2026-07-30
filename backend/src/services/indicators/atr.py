"""
services/indicators/atr.py

Average True Range, computed with Wilder's smoothing method (matches
TradingView's default ATR — same recurrence RSI uses, applied to True
Range instead of price change).
"""

from src.domain.entities.candle import Candle
from src.domain.entities.indicator import IndicatorPoint
from src.domain.interfaces.indicator_calculator import IndicatorCalculator
from src.services.indicators._shared import validate_period


class ATRCalculator(IndicatorCalculator[IndicatorPoint]):
    """Average True Range over `period` candles (Wilder's smoothing)."""

    def __init__(self, period: int = 14) -> None:
        validate_period(period, name="ATR")
        self._period = period

    @property
    def name(self) -> str:
        return f"ATR_{self._period}"

    def min_periods(self) -> int:
        # Need `period` true-range values, each of which needs a previous
        # close — so period + 1 candles.
        return self._period + 1

    def calculate(self, candles: list[Candle]) -> list[IndicatorPoint]:
        period = self._period

        true_ranges: list[float] = []
        for i in range(1, len(candles)):
            high, low, prev_close = candles[i].high, candles[i].low, candles[i - 1].close
            true_ranges.append(max(high - low, abs(high - prev_close), abs(low - prev_close)))

        atr = sum(true_ranges[:period]) / period
        points = [IndicatorPoint(timestamp=candles[period].timestamp, value=atr)]

        for i in range(period, len(true_ranges)):
            atr = (atr * (period - 1) + true_ranges[i]) / period
            points.append(IndicatorPoint(timestamp=candles[i + 1].timestamp, value=atr))

        return points
