"""
services/indicators/vwap.py

Volume Weighted Average Price — cumulative over whatever candles are
provided.

Note: TradingView's VWAP resets at the start of each trading session by
default. This module has no concept of a "session" yet (that's a future
step), so it computes one continuous cumulative VWAP across the candle
list it's given. To match TradingView's intraday VWAP, pass a single
session's candles (e.g. one trading day's worth of intraday candles).
"""

from src.domain.entities.candle import Candle
from src.domain.entities.indicator import IndicatorPoint
from src.domain.interfaces.indicator_calculator import IndicatorCalculator


class VWAPCalculator(IndicatorCalculator[IndicatorPoint]):
    """Cumulative Volume Weighted Average Price."""

    @property
    def name(self) -> str:
        return "VWAP"

    def min_periods(self) -> int:
        return 1

    def calculate(self, candles: list[Candle]) -> list[IndicatorPoint]:
        points: list[IndicatorPoint] = []
        cumulative_pv = 0.0
        cumulative_volume = 0.0

        for candle in candles:
            typical_price = (candle.high + candle.low + candle.close) / 3
            cumulative_pv += typical_price * candle.volume
            cumulative_volume += candle.volume
            value = cumulative_pv / cumulative_volume if cumulative_volume > 0 else typical_price
            points.append(IndicatorPoint(timestamp=candle.timestamp, value=value))

        return points
