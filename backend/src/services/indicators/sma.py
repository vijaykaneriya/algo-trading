"""
services/indicators/sma.py

Simple Moving Average — the unweighted mean closing price over `period`
candles, recomputed with each new candle via a sliding-window sum.
"""

from src.domain.entities.candle import Candle
from src.domain.entities.indicator import IndicatorPoint
from src.domain.interfaces.indicator_calculator import IndicatorCalculator
from src.services.indicators._shared import validate_period


class SMACalculator(IndicatorCalculator[IndicatorPoint]):
    """Simple Moving Average of closing price over `period` candles."""

    def __init__(self, period: int) -> None:
        validate_period(period, name="SMA")
        self._period = period

    @property
    def name(self) -> str:
        return f"SMA_{self._period}"

    def min_periods(self) -> int:
        return self._period

    def calculate(self, candles: list[Candle]) -> list[IndicatorPoint]:
        period = self._period
        window_sum = sum(c.close for c in candles[:period])
        points = [IndicatorPoint(timestamp=candles[period - 1].timestamp, value=window_sum / period)]

        for i in range(period, len(candles)):
            window_sum += candles[i].close - candles[i - period].close
            points.append(IndicatorPoint(timestamp=candles[i].timestamp, value=window_sum / period))

        return points
