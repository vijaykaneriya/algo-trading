"""
domain/entities/market_session.py

MarketSession — the seven session phases MarketSessionAnalyzer classifies
wall-clock time into, and TradingWindowStatus — whether new entries
should be allowed right now. Kept as two separate enums (not one
combined state) because they answer different questions: "what part of
the day is it" (descriptive) vs "should a strategy act on it" (a
decision derived from the session plus the configured caution/blocked
buffers around session boundaries) — see MarketSessionAnalyzer.
"""

from enum import Enum


class MarketSession(str, Enum):
    PRE_OPEN = "PRE_OPEN"
    OPENING = "OPENING"
    MORNING = "MORNING"
    MID_SESSION = "MID_SESSION"
    AFTERNOON = "AFTERNOON"
    CLOSING = "CLOSING"
    POST_MARKET = "POST_MARKET"


class TradingWindowStatus(str, Enum):
    ALLOWED = "ALLOWED"
    CAUTION = "CAUTION"
    BLOCKED = "BLOCKED"
