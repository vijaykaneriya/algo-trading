"""
domain/entities/trading_session.py

TradingSessionState — the orchestrator's operational session workflow
(Step 14 spec: "Pre-market, Market Open, Trading Active, Stop New
Entries, Auto Square Off, Market Closed, Session Finished").

This is deliberately NOT a re-implementation of
domain/entities/market_session.py's MarketSession (PRE_OPEN/OPENING/
MID_SESSION/CLOSING/POST_MARKET) — that is the Market Context Engine's
pure function of wall-clock time (see services/market_session_analyzer.py),
already correct and already used by Risk Management's timing rules and
Trade Management's own square-off window. Duplicating that time-boundary
logic here would violate this step's "Do NOT duplicate business logic."

TradingSessionState is a strictly derived, orchestrator-only workflow
label: MarketSession + MarketContextEngine's own TradingWindowStatus
(ALLOWED/CAUTION/BLOCKED) are the only real inputs, mapped by
resolve_session_state() below (see TradingOrchestrator._update_session()
for where it's called every health/session tick). SESSION_FINISHED is
the one state that isn't purely derived — it's set once per day by the
orchestrator itself after it has confirmed post-market wrap-up
(archiving, final health snapshot) is done, since "the day is fully
finished" isn't a fact the market clock alone can express.
"""

from enum import Enum

from src.domain.entities.market_session import MarketSession, TradingWindowStatus


class TradingSessionState(str, Enum):
    PRE_MARKET = "PRE_MARKET"
    MARKET_OPEN = "MARKET_OPEN"
    TRADING_ACTIVE = "TRADING_ACTIVE"
    STOP_NEW_ENTRIES = "STOP_NEW_ENTRIES"
    AUTO_SQUARE_OFF = "AUTO_SQUARE_OFF"
    MARKET_CLOSED = "MARKET_CLOSED"
    SESSION_FINISHED = "SESSION_FINISHED"

    @property
    def allows_new_entries(self) -> bool:
        return self in (TradingSessionState.MARKET_OPEN, TradingSessionState.TRADING_ACTIVE)


def resolve_session_state(market_session: MarketSession, trading_window: TradingWindowStatus) -> TradingSessionState:
    """Pure mapping — no clock reads, no state of its own. SESSION_FINISHED is never returned here (see module docstring).

    Every MarketSession member gets its own explicit branch — no catch-all — so
    that a member with no branch fails loudly via the final `raise` instead of
    silently resolving to MARKET_CLOSED. (Incident 2026-07-29: MORNING and
    AFTERNOON had no branch and both fell into a `return MARKET_CLOSED` catch-all
    intended only for POST_MARKET, so ViewBreakOut's APPROVED decisions at
    09:50-10:15 IST — squarely inside MORNING — were dropped by
    TradingOrchestrator's session gate as if the market were closed.)
    """
    if market_session is MarketSession.PRE_OPEN:
        return TradingSessionState.PRE_MARKET
    if market_session is MarketSession.OPENING:
        return TradingSessionState.MARKET_OPEN
    if market_session in (MarketSession.MORNING, MarketSession.MID_SESSION, MarketSession.AFTERNOON):
        return (
            TradingSessionState.TRADING_ACTIVE
            if trading_window is TradingWindowStatus.ALLOWED
            else TradingSessionState.STOP_NEW_ENTRIES
        )
    if market_session is MarketSession.CLOSING:
        return TradingSessionState.AUTO_SQUARE_OFF
    if market_session is MarketSession.POST_MARKET:
        return TradingSessionState.MARKET_CLOSED
    raise ValueError(
        f"resolve_session_state: no explicit mapping for MarketSession member {market_session!r} — "
        "add one here rather than falling back to a default; silently defaulting to "
        "MARKET_CLOSED is what caused the 2026-07-29 incident"
    )
