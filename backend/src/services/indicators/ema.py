"""
services/indicators/ema.py

Exponential Moving Average — weights recent closes more heavily than a
Simple Moving Average, via the recurrence in _shared.ema_series().
"""

from src.domain.entities.candle import Candle
from src.domain.entities.indicator import IndicatorPoint
from src.domain.interfaces.indicator_calculator import IndicatorCalculator
from src.services.indicators._shared import ema_series, validate_period


class EMACalculator(IndicatorCalculator[IndicatorPoint]):
    """Exponential Moving Average of closing price with a `period`-length warm-up."""

    def __init__(self, period: int) -> None:
        validate_period(period, name="EMA")
        self._period = period

    @property
    def name(self) -> str:
        return f"EMA_{self._period}"

    def min_periods(self) -> int:
        return self._period

    def calculate(self, candles: list[Candle]) -> list[IndicatorPoint]:
        closes = [c.close for c in candles]
        values = ema_series(closes, self._period)
        timestamps = [c.timestamp for c in candles[self._period - 1 :]]
        return [
            IndicatorPoint(timestamp=ts, value=value)
            for ts, value in zip(timestamps, values, strict=True)
        ]
