"""
domain/entities/context_snapshot.py

ContextSnapshot — the single, complete output of one ContextAnalyzer.analyze()
call: everything the spec's "Context Output" section lists, in one
immutable value. This is the ONLY thing a future Strategy Engine needs
to read (via the MarketContextProvider Protocol — see
domain/interfaces/market_context_provider.py) to answer "are conditions
suitable for evaluating a strategy right now" — it never needs to know
which analyzer produced which field or how the score was weighted.
"""

from dataclasses import dataclass
from datetime import datetime

from src.domain.entities.context_score import ContextScore, ContextStatus
from src.domain.entities.expiry_context import ExpiryContext
from src.domain.entities.market_health import MarketHealth
from src.domain.entities.market_momentum import MomentumState
from src.domain.entities.market_session import MarketSession, TradingWindowStatus
from src.domain.entities.market_trend import TrendDirection
from src.domain.entities.market_volatility import VolatilityLevel


@dataclass(frozen=True, slots=True)
class ContextSnapshot:
    session: MarketSession
    trading_window: TradingWindowStatus
    trend: TrendDirection
    volatility: VolatilityLevel
    momentum: MomentumState
    market_health: MarketHealth
    expiry_context: ExpiryContext
    score: ContextScore
    status: ContextStatus
    timestamp: datetime
