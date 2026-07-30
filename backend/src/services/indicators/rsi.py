"""
services/indicators/rsi.py

Relative Strength Index, computed with Wilder's smoothing method.

Wilder's smoothing (not a plain SMA of gains/losses) is what TradingView's
default RSI uses — a naive SMA-based implementation is a common mistake
that produces visibly different values, especially in the ~50-100 bars
after warm-up before Wilder's recurrence and a plain SMA would coincide.
"""

from src.domain.entities.candle import Candle
from src.domain.entities.indicator import IndicatorPoint
from src.domain.interfaces.indicator_calculator import IndicatorCalculator
from src.services.indicators._shared import validate_period


class RSICalculator(IndicatorCalculator[IndicatorPoint]):
    """Relative Strength Index over `period` price changes (Wilder's smoothing)."""

    def __init__(self, period: int = 14) -> None:
        validate_period(period, name="RSI")
        self._period = period

    @property
    def name(self) -> str:
        return f"RSI_{self._period}"

    def min_periods(self) -> int:
        # Need `period` price changes, which requires period + 1 candles.
        return self._period + 1

    def calculate(self, candles: list[Candle]) -> list[IndicatorPoint]:
        period = self._period
        closes = [c.close for c in candles]

        gains: list[float] = []
        losses: list[float] = []
        for i in range(1, len(closes)):
            change = closes[i] - closes[i - 1]
            gains.append(max(change, 0.0))
            losses.append(max(-change, 0.0))

        avg_gain = sum(gains[:period]) / period
        avg_loss = sum(losses[:period]) / period

        points = [
            IndicatorPoint(timestamp=candles[period].timestamp, value=_rsi_from_averages(avg_gain, avg_loss))
        ]

        for i in range(period, len(gains)):
            avg_gain = (avg_gain * (period - 1) + gains[i]) / period
            avg_loss = (avg_loss * (period - 1) + losses[i]) / period
            points.append(
                IndicatorPoint(
                    timestamp=candles[i + 1].timestamp,
                    value=_rsi_from_averages(avg_gain, avg_loss),
                )
            )

        return points


def _rsi_from_averages(avg_gain: float, avg_loss: float) -> float:
    if avg_gain == 0 and avg_loss == 0:
        return 50.0  # no price movement at all — neutral by convention
    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return 100 - (100 / (1 + rs))
