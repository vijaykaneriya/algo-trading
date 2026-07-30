"""
services/trend_analyzer.py

TrendAnalyzer — classifies price direction from a configurable fast/slow
EMA spread (percent), reusing the existing IndicatorService (Step 7) for
the actual EMA math rather than reimplementing it. This is the intended
use of IndicatorService per its own docstring: "every strategy... will
consume indicator values through this service instead of implementing
indicator math itself" — the Market Context Engine is exactly such a
consumer, calling IndicatorService's public calculate_ema() only.

Insufficient candle history (fewer than the slower EMA period) returns
SIDEWAYS rather than raising — a context engine that crashes because the
underlying has only just started trading (or a lookback window is
briefly thin) is worse than one that honestly reports "no trend signal
yet" via the most neutral state.
"""

from src.domain.entities.candle import Candle
from src.domain.entities.market_trend import TrendDirection
from src.services.context_configuration import ContextConfiguration
from src.services.indicator_service import IndicatorService


class TrendAnalyzer:
    def __init__(self, indicator_service: IndicatorService) -> None:
        self._indicator_service = indicator_service

    def analyze(self, candles: list[Candle], config: ContextConfiguration) -> TrendDirection:
        required = max(config.trend_fast_ema_period, config.trend_slow_ema_period)
        if len(candles) < required:
            return TrendDirection.SIDEWAYS

        fast_ema = self._indicator_service.calculate_ema(candles, config.trend_fast_ema_period)[-1].value
        slow_ema = self._indicator_service.calculate_ema(candles, config.trend_slow_ema_period)[-1].value
        if slow_ema == 0:
            return TrendDirection.SIDEWAYS

        spread_percent = (fast_ema - slow_ema) / slow_ema * 100

        if spread_percent >= config.trend_strong_threshold_percent:
            return TrendDirection.STRONG_UPTREND
        if spread_percent >= config.trend_sideways_threshold_percent:
            return TrendDirection.WEAK_UPTREND
        if spread_percent > -config.trend_sideways_threshold_percent:
            return TrendDirection.SIDEWAYS
        if spread_percent > -config.trend_strong_threshold_percent:
            return TrendDirection.WEAK_DOWNTREND
        return TrendDirection.STRONG_DOWNTREND
