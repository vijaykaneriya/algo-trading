"""
tests/unit/test_trade_management_engine.py

New baseline test file for TradeManagementEngine — none existed before
this step. Deliberately scoped to set_trailing_stop_percent() (the one
new method this step adds), not an attempt to backfill full engine
coverage, which is a separate, larger, unrelated task.
"""

from datetime import datetime, time, timezone
from unittest.mock import MagicMock

import pytest

from src.domain.entities.managed_trade import ManagedTrade
from src.domain.entities.position import OptionType
from src.domain.entities.trade_event import TradeEventType
from src.domain.entities.trade_status import TradeStatus
from src.services.trade_management_config import TradeManagementConfig
from src.services.trade_management_engine import TradeManagementEngine

_CONFIG = TradeManagementConfig(
    initial_stop_loss_percent=1.0,
    initial_target_percent=2.0,
    initial_trailing_stop_percent=0.5,
    breakeven_trigger_percent=1.0,
    partial_exit_trigger_percent=1.5,
    partial_exit_percent=50.0,
    partial_exit_quantity=0,
    market_close_exit_time=time(15, 20),
    max_trade_duration_minutes=0,
    sync_interval_seconds=5.0,
    monitor_poll_interval_seconds=1.0,
)


def _engine() -> TradeManagementEngine:
    return TradeManagementEngine(broker=MagicMock(), config=_CONFIG)


def _trade(symbol: str = "NIFTY", *, status: TradeStatus = TradeStatus.OPEN, trailing_stop_percent: float = 0.5) -> ManagedTrade:
    return ManagedTrade(
        trade_id="MT-test",
        symbol=symbol,
        strategy_name="Alpha",
        option_type=OptionType.CALL,
        status=status,
        original_quantity=50,
        remaining_quantity=50,
        entry_price=100.0,
        average_price=100.0,
        current_price=105.0,
        stop_loss_price=95.0,
        target_price=110.0,
        trailing_stop_percent=trailing_stop_percent,
        highest_price_since_entry=105.0,
        breakeven_triggered=False,
        entry_time=datetime.now(timezone.utc),
    )


class TestSetTrailingStopPercent:
    async def test_updates_the_trade_and_emits_trade_updated(self):
        engine = _engine()
        trade = _trade()
        engine._trades[trade.symbol] = trade
        events = []
        engine.on_event(events.append)

        await engine.set_trailing_stop_percent("NIFTY", 2.0)

        assert trade.trailing_stop_percent == 2.0
        assert len(events) == 1
        assert events[0].event_type == TradeEventType.TRADE_UPDATED
        assert events[0].payload["field"] == "trailing_stop_percent"
        assert events[0].payload["old"] == 0.5
        assert events[0].payload["new"] == 2.0

    async def test_raises_for_an_unknown_symbol(self):
        engine = _engine()
        with pytest.raises(ValueError, match="No active trade"):
            await engine.set_trailing_stop_percent("DOES_NOT_EXIST", 2.0)

    async def test_raises_for_an_inactive_trade(self):
        engine = _engine()
        trade = _trade(status=TradeStatus.TARGET_HIT)
        engine._trades[trade.symbol] = trade

        with pytest.raises(ValueError, match="No active trade"):
            await engine.set_trailing_stop_percent("NIFTY", 2.0)

    async def test_actually_changes_what_monitor_tick_uses_for_the_trailing_stop(self):
        """Regression guard for the whole reason this method exists: unlike update_stop_loss()'s
        one-shot overwrite, trailing_stop_percent must be the field re-evaluated every tick."""
        from src.services.trade_management_engine import _effective_stop_and_status_public

        engine = _engine()
        trade = _trade(trailing_stop_percent=0.0)
        trade.highest_price_since_entry = 120.0
        engine._trades[trade.symbol] = trade

        before, _ = _effective_stop_and_status_public(trade)
        await engine.set_trailing_stop_percent("NIFTY", 10.0)
        after, status = _effective_stop_and_status_public(trade)

        assert after != before
        assert after == pytest.approx(120.0 * 0.9)
        assert status == TradeStatus.TRAILING_STOP_EXIT
