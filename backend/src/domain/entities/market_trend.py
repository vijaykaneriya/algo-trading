"""
domain/entities/market_trend.py

TrendDirection — TrendAnalyzer's classification of price direction, from
a configurable fast/slow EMA spread (never RSI/MACD-hardcoded periods —
see services/trend_analyzer.py). Five ordered states, deliberately
declared in this order (STRONG_DOWNTREND ... STRONG_UPTREND) — ContextScorer
relies on Python enum member order to derive a structural 0-100 position
for each state without a separate hardcoded point-value table (same
"ordinal position, not a magic-number lookup" approach CandidateScorer
used in Step 10.6).
"""

from enum import Enum


class TrendDirection(str, Enum):
    STRONG_DOWNTREND = "STRONG_DOWNTREND"
    WEAK_DOWNTREND = "WEAK_DOWNTREND"
    SIDEWAYS = "SIDEWAYS"
    WEAK_UPTREND = "WEAK_UPTREND"
    STRONG_UPTREND = "STRONG_UPTREND"
