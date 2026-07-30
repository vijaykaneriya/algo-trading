"""
tests/unit/test_managed_trade_persistence_regression.py

Critical persistence gap (found during the PositionPriceRouter
architecture review, same session as Bug 3): PersistenceService.
record_managed_trade() — the write path behind GET /trades/history and
the dashboard's Recent Trades — was only ever called for trades
monitor_tick() itself decided to close (TradeMonitor's on_trades_changed
hook, api/dependencies/trade.py), never for trades reconcile() finds
already closed at the broker (_mark_closed_externally(), trade_management_
engine.py) — which is now the DOMINANT close path, since
PositionPriceRouter drives PaperBroker.update_market_price() off live
ticks, faster than TradeManagementEngine's own poll loop.

Fixed by moving record_managed_trade() to the ONE signal every closing
path already emits exactly once, uniformly: the TRADE_CLOSED TradeEvent
(_execute_full_exit/_mark_closed_externally/emergency_exit, each gated
by trade.status.is_active so only one can ever fire per trade — see
api/dependencies/trade.py's _persist_managed_trade(), hung off
_on_trade_event() next to the pre-existing _persist_position_closed()).
The three manual routes' (exit/squareoff-all/emergency-exit) own direct
record_managed_trade() calls were removed — they'd otherwise double-
persist, since those routes' engine calls also emit TRADE_CLOSED.

This test exercises the REAL production functions (_on_trade_event,
_on_trades_changed, _persist_managed_trade) imported directly from
api/dependencies/trade.py — not copies — against an isolated harness:
monkeypatches that module's _engine global to a locally-built
TradeManagementEngine/PaperBroker pair, and database.get_persistence_service
to a PersistenceService bound to the test's isolated session_factory
fixture (see tests/conftest.py), so no real app state is touched.
"""

from datetime import UTC, datetime, time

import src.api.dependencies.database as database_module
import src.api.dependencies.trade as trade_module
from src.domain.entities.order import OrderRequest, OrderSide, OrderType
from src.services.brokers.paper_broker import BrokerConfig, PaperBroker
from src.services.persistence_service import PersistenceService
from src.services.risk_config import RiskConfig
from src.services.trade_management_config import TradeManagementConfig
from src.services.trade_management_engine import TradeManagementEngine

_SYMBOL_A = "NIFTY_50-2026-08-04-24300-CE"
_SYMBOL_B = "BANKNIFTY-2026-08-25-57200-PE"
_STRATEGY = "ViewBreakOut"

_BROKER_CONFIG = BrokerConfig(initial_capital=200_000.0, brokerage_per_order=20.0)
_RISK_CONFIG = RiskConfig(
    default_quantity=50, default_stop_loss_percent=1.0, default_target_percent=2.0, default_trailing_stop_percent=0.5,
    max_daily_loss=5000.0, max_open_trades=5, max_risk_per_trade_percent=2.0,
)
_TME_CONFIG = TradeManagementConfig(
    initial_stop_loss_percent=1.0, initial_target_percent=2.0, initial_trailing_stop_percent=0.5,
    breakeven_trigger_percent=0.0, partial_exit_trigger_percent=0.0, partial_exit_percent=50.0,
    partial_exit_quantity=0, market_close_exit_time=time(23, 59),  # effectively disabled — must never fire before this test's own price-based exit, regardless of real wall-clock IST time
    max_trade_duration_minutes=0, sync_interval_seconds=30.0, monitor_poll_interval_seconds=2.0,
)


class _Harness:
    """Wires the REAL api.dependencies.trade event handlers onto a local
    engine/broker pair and a test-isolated PersistenceService, via
    monkeypatching the two module globals those handlers read."""

    def __init__(self, monkeypatch, session_factory) -> None:
        self.broker = PaperBroker(_BROKER_CONFIG, _RISK_CONFIG)
        self.engine = TradeManagementEngine(self.broker, _TME_CONFIG)
        self.persistence = PersistenceService(session_factory)

        monkeypatch.setattr(trade_module, "_engine", self.engine)
        monkeypatch.setattr(database_module, "get_persistence_service", lambda: self.persistence)
        trade_module._position_db_ids.clear()

        self.engine.on_event(trade_module._on_trade_event)

    async def open_position(self, symbol: str, ltp: float) -> None:
        await self.broker.start()
        request = OrderRequest(symbol=symbol, side=OrderSide.BUY, order_type=OrderType.MARKET, quantity=50, strategy_name=_STRATEGY, reference_price=ltp)
        order = await self.broker.place_order(request)
        assert order.status.value == "FILLED"
        await self.engine.reconcile()  # adopts it, fires TRADE_OPENED
        await _settle_created_tasks()

    async def close_via_monitor_tick(self, symbol: str) -> None:
        """Path #1: TradeManagementEngine's own state machine decides the exit —
        set the broker's own current_price directly (no update_market_price()
        call at all) so PaperBroker itself never auto-closes; only monitor_tick()'s
        state.evaluate() sees the new price and drives the close."""
        [position] = [p for p in await self.broker.get_open_positions() if p.symbol == symbol]
        position.current_price = position.target_price + 1.0
        changed = await self.engine.monitor_tick()
        await trade_module._on_trades_changed(changed)  # the real TradeMonitor persistence hook (audit only, post-fix)
        await _settle_created_tasks()
        return changed

    async def close_via_reconcile(self, symbol: str) -> None:
        """Path #2: PaperBroker closes it first (exactly what PositionPriceRouter
        drives via update_market_price()), TradeManagementEngine only learns via
        the next reconcile()."""
        [position] = [p for p in await self.broker.get_open_positions() if p.symbol == symbol]
        target = position.target_price
        closed = await self.broker.update_market_price(symbol, target + 1.0)
        assert len(closed) == 1  # broker-level close already happened
        await self.engine.reconcile()  # _mark_closed_externally() fires TRADE_CLOSED
        await _settle_created_tasks()


async def _settle_created_tasks() -> None:
    """_on_trade_event schedules persistence via asyncio.create_task() — let it run."""
    import asyncio

    for _ in range(5):
        pending = [t for t in asyncio.all_tasks() if not t.done() and t is not asyncio.current_task()]
        if not pending:
            return
        await asyncio.gather(*pending)


class TestManagedTradePersistenceRegression:
    async def test_monitor_tick_driven_close_is_persisted(self, monkeypatch, session_factory):
        harness = _Harness(monkeypatch, session_factory)
        await harness.open_position(_SYMBOL_A, ltp=145.0)

        await harness.close_via_monitor_tick(_SYMBOL_A)
        await _settle_created_tasks()

        rows = await harness.persistence.get_trade_history(symbol=_SYMBOL_A)
        assert len(rows) == 1
        assert rows[0].exit_reason == "TARGET"

    async def test_reconcile_driven_close_is_persisted(self, monkeypatch, session_factory):
        """The exact gap this fix closes: before it, this assertion failed (0 rows)."""
        harness = _Harness(monkeypatch, session_factory)
        await harness.open_position(_SYMBOL_A, ltp=145.0)

        await harness.close_via_reconcile(_SYMBOL_A)
        await _settle_created_tasks()

        rows = await harness.persistence.get_trade_history(symbol=_SYMBOL_A)
        assert len(rows) == 1

    async def test_no_duplicate_rows_for_either_path(self, monkeypatch, session_factory):
        harness = _Harness(monkeypatch, session_factory)
        await harness.open_position(_SYMBOL_A, ltp=145.0)
        await harness.open_position(_SYMBOL_B, ltp=200.0)

        await harness.close_via_monitor_tick(_SYMBOL_A)
        await harness.close_via_reconcile(_SYMBOL_B)
        await _settle_created_tasks()
        # A second reconcile (e.g. TradeMonitor's next sync tick) must not re-persist anything.
        await harness.engine.reconcile()
        await _settle_created_tasks()

        assert len(await harness.persistence.get_trade_history(symbol=_SYMBOL_A)) == 1
        assert len(await harness.persistence.get_trade_history(symbol=_SYMBOL_B)) == 1

    async def test_dashboard_history_endpoint_data_source_returns_exactly_one_row(self, monkeypatch, session_factory):
        """get_trade_history() is exactly what GET /trades/history (database.py) returns —
        same call, no symbol filter, mirroring the dashboard's real query."""
        harness = _Harness(monkeypatch, session_factory)
        await harness.open_position(_SYMBOL_A, ltp=145.0)
        await harness.close_via_reconcile(_SYMBOL_A)
        await _settle_created_tasks()

        rows = await harness.persistence.get_trade_history()
        matching = [r for r in rows if r.symbol == _SYMBOL_A]
        assert len(matching) == 1

    async def test_pnl_entry_exit_reason_identical_between_both_paths(self, monkeypatch, session_factory):
        harness = _Harness(monkeypatch, session_factory)
        await harness.open_position(_SYMBOL_A, ltp=145.0)
        await harness.open_position(_SYMBOL_B, ltp=145.0)

        await harness.close_via_monitor_tick(_SYMBOL_A)
        await harness.close_via_reconcile(_SYMBOL_B)
        await _settle_created_tasks()

        [row_a] = await harness.persistence.get_trade_history(symbol=_SYMBOL_A)
        [row_b] = await harness.persistence.get_trade_history(symbol=_SYMBOL_B)

        assert row_a.entry_price == row_b.entry_price == 145.0
        assert row_a.exit_price == row_b.exit_price  # both closed at target+1.0 off the same entry
        assert row_a.gross_pnl == row_b.gross_pnl
        assert row_a.net_pnl == row_b.net_pnl
        # monitor_tick()'s own TradeStatus.TARGET_HIT and reconcile()'s
        # _exit_reason_to_status(ExitReason.TARGET) both resolve to the same
        # TradeStatus.TARGET_HIT -> "TARGET" mapping (persistence_service.py's
        # _MANAGED_STATUS_TO_EXIT_REASON) — genuinely identical, not just similar.
        assert row_a.exit_reason == row_b.exit_reason == "TARGET"

    async def test_manual_exit_route_path_still_persists_exactly_once(self, monkeypatch, session_factory):
        """Regression safety for removing the three routes' own direct
        record_managed_trade() calls (api/v1/routes/trade.py) — exit_trade()
        must still result in exactly one persisted row, now via the same
        TRADE_CLOSED hook instead of the route's own inline call."""
        harness = _Harness(monkeypatch, session_factory)
        await harness.open_position(_SYMBOL_A, ltp=145.0)

        [managed_trade] = harness.engine.get_open_trades()
        await harness.engine.exit_trade(managed_trade.trade_id)
        await _settle_created_tasks()

        rows = await harness.persistence.get_trade_history(symbol=_SYMBOL_A)
        assert len(rows) == 1
        assert rows[0].exit_reason == "MANUAL"
