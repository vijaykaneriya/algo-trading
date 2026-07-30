"""
domain/entities/market_volatility.py

VolatilityLevel — VolatilityAnalyzer's classification, from configurable
ATR-as-percent-of-price thresholds today. Architecture leaves room for a
future VIX-based (or any other) volatility source: VolatilityAnalyzer.analyze()
already accepts an optional external volatility reading that, when
present, is used INSTEAD of the ATR calculation — see that class's
docstring — so swapping in India VIX later is a data-source change, not
a change to this enum or its classification thresholds.

Unlike TrendDirection, NORMAL is the "best" (most favorable) state here,
not an endpoint — ContextScorer scores this by distance from NORMAL, not
by ordinal position (see services/context_scorer.py).
"""

from enum import Enum


class VolatilityLevel(str, Enum):
    VERY_LOW = "VERY_LOW"
    LOW = "LOW"
    NORMAL = "NORMAL"
    HIGH = "HIGH"
    EXTREME = "EXTREME"
