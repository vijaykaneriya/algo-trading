"""
services/indicators/macd.py

Moving Average Convergence Divergence.

  MACD line = EMA(fast) - EMA(slow)
  Signal    = EMA(MACD line, signal_period)
  Histogram = MACD line - Signal

Defaults (12, 26, 9) match TradingView's standard MACD settings.
"""

from src.domain.entities.candle import Candle
from src.domain.entities.indicator import MACDPoint
from src.domain.interfaces.indicator_calculator import IndicatorCalculator
from src.services.indicators._shared import ema_series, validate_period


class MACDCalculator(IndicatorCalculator[MACDPoint]):
    """MACD line, signal line, and histogram from two EMAs of closing price."""

    def __init__(self, fast_period: int = 12, slow_period: int = 26, signal_period: int = 9) -> None:
        validate_period(fast_period, name="MACD fast_period")
        validate_period(slow_period, name="MACD slow_period")
        validate_period(signal_period, name="MACD signal_period")
        if fast_period >= slow_period:
            raise ValueError(
                f"MACD: fast_period ({fast_period}) must be less than slow_period ({slow_period})"
            )
        self._fast = fast_period
        self._slow = slow_period
        self._signal = signal_period

    @property
    def name(self) -> str:
        return f"MACD_{self._fast}_{self._slow}_{self._signal}"

    def min_periods(self) -> int:
        # Signal line needs `signal_period` MACD values, and the first MACD
        # value needs the slow EMA warmed up (slow_period candles).
        return self._slow + self._signal - 1

    def calculate(self, candles: list[Candle]) -> list[MACDPoint]:
        closes = [c.close for c in candles]
        fast_values = ema_series(closes, self._fast)   # starts at candle index fast-1
        slow_values = ema_series(closes, self._slow)   # starts at candle index slow-1

        # MACD is only defined once both EMAs exist — align the faster
        # (longer) series to the slow EMA's start.
        offset = self._slow - self._fast
        aligned_fast = fast_values[offset:]
        macd_line = [f - s for f, s in zip(aligned_fast, slow_values, strict=True)]

        signal_line = ema_series(macd_line, self._signal)
        macd_aligned = macd_line[self._signal - 1 :]
        histogram = [m - s for m, s in zip(macd_aligned, signal_line, strict=True)]

        start = self._slow - 1 + self._signal - 1
        timestamps = [c.timestamp for c in candles[start:]]

        return [
            MACDPoint(timestamp=ts, macd=m, signal=s, histogram=h)
            for ts, m, s, h in zip(timestamps, macd_aligned, signal_line, histogram, strict=True)
        ]
