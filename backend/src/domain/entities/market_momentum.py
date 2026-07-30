"""
domain/entities/market_momentum.py

MomentumState — MomentumAnalyzer's classification, from a configurable
rate-of-change (ROC) lookback and thresholds. Deliberately a distinct
indicator from TrendAnalyzer's EMA spread (not just a re-label of trend)
— trend describes direction over a longer moving-average baseline;
momentum describes how fast price has moved recently. A market can be in
a WEAK_UPTREND with STRONG_BULLISH momentum (accelerating) or STRONG_BULLISH
momentum fading into SIDEWAYS trend — the two are meant to disagree
sometimes, which is exactly the information a strategy benefits from.
"""

from enum import Enum


class MomentumState(str, Enum):
    STRONG_BEARISH = "STRONG_BEARISH"
    BEARISH = "BEARISH"
    NEUTRAL = "NEUTRAL"
    BULLISH = "BULLISH"
    STRONG_BULLISH = "STRONG_BULLISH"
