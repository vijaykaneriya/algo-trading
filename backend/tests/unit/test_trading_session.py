"""
tests/unit/test_trading_session.py

Regression coverage for the 2026-07-29 session-gate incident:
resolve_session_state() had no explicit branch for MarketSession.MORNING
or MarketSession.AFTERNOON, so both silently fell into a catch-all
`return TradingSessionState.MARKET_CLOSED` written for POST_MARKET only.
ViewBreakOut's APPROVED decisions between 09:30-11:30 IST (MORNING) and
13:00-15:15 IST (AFTERNOON) were dropped by TradingOrchestrator's
session gate as if the market were closed, even though it was open.

Covers every MarketSession member explicitly (no reliance on iteration
order matching production wiring) plus the fail-loud guard for any
future MarketSession member that arrives without a matching branch here.
"""

import pytest

from src.domain.entities.market_session import MarketSession, TradingWindowStatus
from src.domain.entities.trading_session import TradingSessionState, resolve_session_state


class TestResolveSessionStateEveryMember:
    """One assertion per MarketSession member — deliberately not parametrized
    over `list(MarketSession)` so a newly added member can't sneak past this
    file without a human adding its own explicit case here too."""

    def test_pre_open_maps_to_pre_market(self):
        assert resolve_session_state(MarketSession.PRE_OPEN, TradingWindowStatus.BLOCKED) is TradingSessionState.PRE_MARKET

    def test_opening_maps_to_market_open(self):
        assert resolve_session_state(MarketSession.OPENING, TradingWindowStatus.CAUTION) is TradingSessionState.MARKET_OPEN

    def test_morning_allowed_maps_to_trading_active(self):
        assert resolve_session_state(MarketSession.MORNING, TradingWindowStatus.ALLOWED) is TradingSessionState.TRADING_ACTIVE

    def test_morning_not_allowed_maps_to_stop_new_entries(self):
        assert resolve_session_state(MarketSession.MORNING, TradingWindowStatus.CAUTION) is TradingSessionState.STOP_NEW_ENTRIES
        assert resolve_session_state(MarketSession.MORNING, TradingWindowStatus.BLOCKED) is TradingSessionState.STOP_NEW_ENTRIES

    def test_mid_session_allowed_maps_to_trading_active(self):
        assert resolve_session_state(MarketSession.MID_SESSION, TradingWindowStatus.ALLOWED) is TradingSessionState.TRADING_ACTIVE

    def test_mid_session_not_allowed_maps_to_stop_new_entries(self):
        assert resolve_session_state(MarketSession.MID_SESSION, TradingWindowStatus.CAUTION) is TradingSessionState.STOP_NEW_ENTRIES
        assert resolve_session_state(MarketSession.MID_SESSION, TradingWindowStatus.BLOCKED) is TradingSessionState.STOP_NEW_ENTRIES

    def test_afternoon_allowed_maps_to_trading_active(self):
        assert resolve_session_state(MarketSession.AFTERNOON, TradingWindowStatus.ALLOWED) is TradingSessionState.TRADING_ACTIVE

    def test_afternoon_not_allowed_maps_to_stop_new_entries(self):
        assert resolve_session_state(MarketSession.AFTERNOON, TradingWindowStatus.CAUTION) is TradingSessionState.STOP_NEW_ENTRIES
        assert resolve_session_state(MarketSession.AFTERNOON, TradingWindowStatus.BLOCKED) is TradingSessionState.STOP_NEW_ENTRIES

    def test_closing_maps_to_auto_square_off(self):
        assert resolve_session_state(MarketSession.CLOSING, TradingWindowStatus.BLOCKED) is TradingSessionState.AUTO_SQUARE_OFF

    def test_post_market_maps_to_market_closed(self):
        assert resolve_session_state(MarketSession.POST_MARKET, TradingWindowStatus.BLOCKED) is TradingSessionState.MARKET_CLOSED


class TestResolveSessionStateCoversEveryEnumMember:
    def test_every_market_session_member_has_a_result(self):
        """Fails immediately (KeyError/ValueError) if MarketSession ever grows a
        member without an update to this mapping table — the exact class of bug
        that shipped on 2026-07-29."""
        expected = {
            MarketSession.PRE_OPEN: TradingSessionState.PRE_MARKET,
            MarketSession.OPENING: TradingSessionState.MARKET_OPEN,
            MarketSession.MORNING: TradingSessionState.TRADING_ACTIVE,
            MarketSession.MID_SESSION: TradingSessionState.TRADING_ACTIVE,
            MarketSession.AFTERNOON: TradingSessionState.TRADING_ACTIVE,
            MarketSession.CLOSING: TradingSessionState.AUTO_SQUARE_OFF,
            MarketSession.POST_MARKET: TradingSessionState.MARKET_CLOSED,
        }
        assert set(expected.keys()) == set(MarketSession), (
            "MarketSession gained/lost a member — update this test's mapping table "
            "(and resolve_session_state's branches) to match"
        )
        for market_session, expected_state in expected.items():
            assert resolve_session_state(market_session, TradingWindowStatus.ALLOWED) is expected_state


class TestResolveSessionStateFailsLoudOnUnhandledMember:
    def test_unrecognized_market_session_raises_instead_of_defaulting(self):
        """Simulates a future MarketSession member nobody added a branch for —
        must raise, never silently resolve to MARKET_CLOSED."""

        class _FutureMarketSession:
            """Deliberately not a MarketSession member — stands in for a value
            added to the enum after this code was written but before this
            function was updated."""

        with pytest.raises(ValueError, match="no explicit mapping"):
            resolve_session_state(_FutureMarketSession(), TradingWindowStatus.ALLOWED)


class TestAllowsNewEntries:
    def test_only_market_open_and_trading_active_allow_new_entries(self):
        allowing = {TradingSessionState.MARKET_OPEN, TradingSessionState.TRADING_ACTIVE}
        for state in TradingSessionState:
            assert state.allows_new_entries is (state in allowing), state
