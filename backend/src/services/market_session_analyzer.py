"""
services/market_session_analyzer.py

MarketSessionAnalyzer — pure, stateless, config-driven classification of
"what part of the trading day is it" and "should new entries be allowed
right now." Both methods take `now` explicitly (never call
datetime.now() internally) so a single ContextAnalyzer.analyze() pass
uses one consistent instant throughout — same reasoning ScannerContext
captured `now` once per scan in Step 10.6.

Session boundaries are derived from market_open_time/market_close_time
plus a handful of duration/offset knobs (opening_session_minutes,
closing_session_minutes, ...) rather than seven independent absolute
times — one source of truth for "when does the market open," matching
how RiskManagerConfig's trading-hours fields are the single source of
truth for TradingHoursRule/MarketStatusRule (Step 11).
"""

from datetime import datetime, time, timedelta

from src.domain.entities.market_session import MarketSession, TradingWindowStatus
from src.services.context_configuration import ContextConfiguration
from src.services.context_time_utils import ist_time_and_weekday


class MarketSessionAnalyzer:
    def determine_session(self, now: datetime, config: ContextConfiguration) -> MarketSession:
        current, _ = ist_time_and_weekday(now)
        opening_end = _add_minutes(config.market_open_time, config.opening_session_minutes)
        closing_start = _add_minutes(config.market_close_time, -config.closing_session_minutes)

        if current < config.pre_open_start_time:
            return MarketSession.PRE_OPEN
        if current < config.market_open_time:
            return MarketSession.PRE_OPEN
        if current < opening_end:
            return MarketSession.OPENING
        if current < config.mid_session_start_time:
            return MarketSession.MORNING
        if current < config.afternoon_session_start_time:
            return MarketSession.MID_SESSION
        if current < closing_start:
            return MarketSession.AFTERNOON
        if current < config.market_close_time:
            return MarketSession.CLOSING
        return MarketSession.POST_MARKET

    def determine_trading_window(
        self, now: datetime, session: MarketSession, config: ContextConfiguration
    ) -> TradingWindowStatus:
        current, _ = ist_time_and_weekday(now)

        if session in (MarketSession.PRE_OPEN, MarketSession.POST_MARKET):
            return TradingWindowStatus.BLOCKED

        blocked_open_end = _add_minutes(config.market_open_time, config.trading_blocked_open_minutes)
        caution_open_end = _add_minutes(blocked_open_end, config.trading_caution_open_minutes)
        blocked_close_start = _add_minutes(config.market_close_time, -config.trading_blocked_close_minutes)
        caution_close_start = _add_minutes(blocked_close_start, -config.trading_caution_close_minutes)

        if current < blocked_open_end or current >= blocked_close_start:
            return TradingWindowStatus.BLOCKED
        if config.lunch_break_enabled and config.lunch_start_time <= current < config.lunch_end_time:
            return TradingWindowStatus.BLOCKED
        if current < caution_open_end or current >= caution_close_start:
            return TradingWindowStatus.CAUTION
        return TradingWindowStatus.ALLOWED


def _add_minutes(base: time, minutes: int) -> time:
    """Adds minutes to a time-of-day, staying within a single day (session windows never wrap midnight)."""
    combined = datetime(2000, 1, 1, base.hour, base.minute, base.second) + timedelta(minutes=minutes)
    return combined.time()
