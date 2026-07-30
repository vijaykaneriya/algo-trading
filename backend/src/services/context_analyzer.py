"""
services/context_analyzer.py

ContextAnalyzer — composes MarketSessionAnalyzer, TrendAnalyzer,
VolatilityAnalyzer, MomentumAnalyzer, MarketHealthAnalyzer, and
ContextScorer into one ContextSnapshot per call. This is the "Analyze
Market -> Generate Context" half of the spec's execution flow;
MarketContextEngine (the orchestrator) owns "Live Market" (fetching
candles) and "Publish Context" (caching + events) around it.

Expiry classification lives here (not a dedicated analyzer class, since
the spec's Architecture "Create" list doesn't name one) and depends only
on ExpirySource — see domain/interfaces/expiry_source.py for why that's
a Protocol, not a direct InstrumentSelectionEngine import.
"""

from datetime import date, datetime, timedelta

from src.domain.entities.candle import Candle
from src.domain.entities.context_snapshot import ContextSnapshot
from src.domain.entities.expiry_context import ExpiryContext, ExpiryContextType
from src.domain.interfaces.expiry_source import ExpirySource
from src.services.context_configuration import ContextConfiguration
from src.services.context_scorer import ContextScorer
from src.services.context_time_utils import ist_date
from src.services.market_health_analyzer import MarketHealthAnalyzer
from src.services.market_session_analyzer import MarketSessionAnalyzer
from src.services.momentum_analyzer import MomentumAnalyzer
from src.services.trend_analyzer import TrendAnalyzer
from src.services.volatility_analyzer import VolatilityAnalyzer


class ContextAnalyzer:
    def __init__(
        self,
        session_analyzer: MarketSessionAnalyzer,
        trend_analyzer: TrendAnalyzer,
        volatility_analyzer: VolatilityAnalyzer,
        momentum_analyzer: MomentumAnalyzer,
        health_analyzer: MarketHealthAnalyzer,
        scorer: ContextScorer,
        expiry_source: ExpirySource,
    ) -> None:
        self._session_analyzer = session_analyzer
        self._trend_analyzer = trend_analyzer
        self._volatility_analyzer = volatility_analyzer
        self._momentum_analyzer = momentum_analyzer
        self._health_analyzer = health_analyzer
        self._scorer = scorer
        self._expiry_source = expiry_source

    def analyze(self, candles: list[Candle], now: datetime, config: ContextConfiguration) -> ContextSnapshot:
        session = self._session_analyzer.determine_session(now, config)
        trading_window = self._session_analyzer.determine_trading_window(now, session, config)
        trend = self._trend_analyzer.analyze(candles, config)
        volatility = self._volatility_analyzer.analyze(candles, config)
        momentum = self._momentum_analyzer.analyze(candles, config)
        market_health = self._health_analyzer.analyze(candles, trend, config)
        expiry_context = self._classify_expiry(now)

        score = self._scorer.score(trend, volatility, momentum, market_health, trading_window, config)
        status = self._scorer.derive_status(score, config)

        return ContextSnapshot(
            session=session,
            trading_window=trading_window,
            trend=trend,
            volatility=volatility,
            momentum=momentum,
            market_health=market_health,
            expiry_context=expiry_context,
            score=score,
            status=status,
            timestamp=now,
        )

    def _classify_expiry(self, now: datetime) -> ExpiryContext:
        expiry_date = self._expiry_source.get_current_expiry()
        if expiry_date is None:
            return ExpiryContext(expiry_type=ExpiryContextType.NORMAL_DAY, expiry_date=None, days_to_expiry=None)

        today = ist_date(now)
        days_to_expiry = (expiry_date - today).days
        if expiry_date != today:
            return ExpiryContext(
                expiry_type=ExpiryContextType.NORMAL_DAY, expiry_date=expiry_date, days_to_expiry=days_to_expiry
            )

        expiry_type = (
            ExpiryContextType.MONTHLY_EXPIRY
            if _is_last_weekday_occurrence_in_month(expiry_date)
            else ExpiryContextType.WEEKLY_EXPIRY
        )
        return ExpiryContext(expiry_type=expiry_type, expiry_date=expiry_date, days_to_expiry=0)


def _is_last_weekday_occurrence_in_month(d: date) -> bool:
    """True if `d` is the last occurrence of its weekday within its calendar month — no hardcoded weekday."""
    return (d + timedelta(days=7)).month != d.month
