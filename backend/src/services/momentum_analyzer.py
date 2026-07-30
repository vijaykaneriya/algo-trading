"""
services/momentum_analyzer.py

MomentumAnalyzer — classifies recent price acceleration via a
configurable-lookback rate of change (ROC%), deliberately NOT reusing
TrendAnalyzer's EMA spread: trend describes direction relative to a
longer moving-average baseline, momentum describes how fast price has
moved over a short, independent lookback. Pure arithmetic over Candle
closes — no IndicatorService dependency needed, since ROC isn't one of
its six supported indicators and doesn't need to be added there just for
this.
"""

from src.domain.entities.candle import Candle
from src.domain.entities.market_momentum import MomentumState
from src.services.context_configuration import ContextConfiguration


class MomentumAnalyzer:
    def analyze(self, candles: list[Candle], config: ContextConfiguration) -> MomentumState:
        period = config.momentum_roc_period
        if len(candles) <= period or candles[-1 - period].close == 0:
            return MomentumState.NEUTRAL

        current_close = candles[-1].close
        past_close = candles[-1 - period].close
        roc_percent = (current_close - past_close) / past_close * 100

        if roc_percent >= config.momentum_strong_bullish_min_percent:
            return MomentumState.STRONG_BULLISH
        if roc_percent >= config.momentum_bullish_min_percent:
            return MomentumState.BULLISH
        if roc_percent > config.momentum_bearish_max_percent:
            return MomentumState.NEUTRAL
        if roc_percent > config.momentum_strong_bearish_max_percent:
            return MomentumState.BEARISH
        return MomentumState.STRONG_BEARISH
