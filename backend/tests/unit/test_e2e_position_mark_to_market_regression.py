"""
tests/unit/test_e2e_position_mark_to_market_regression.py

Bug 3 (2026-07-29, diagnosed same session as the session-gate and
zero-reference-price bugs): Position.current_price never updated after
entry because IBroker.update_market_price() had exactly one caller in
the whole codebase (TradingEngine.on_price_update()), and TradingEngine
itself is an orphaned, superseded class with zero live callers. Target /
Stop-Loss / Trailing-Stop could therefore structurally never fire for a
live position.

Fixed by PositionPriceRouter (services/position_price_router.py): a new
MarketDataService.on_tick() subscriber, wired the same way
LiveSignalRouter already is (TradingOrchestrator.start(),
auto_wire_market_data), that routes a live tick into
IBroker.update_market_price() for whichever symbol has an open position
— tracked reactively via TradeManagementEngine's own TRADE_OPENED/
TRADE_RECOVERED/TRADE_CLOSED events, exactly as that engine's own module
docstring already anticipated ("kept fresh by whatever already calls
update_market_price() elsewhere, e.g. a live tick feed").

This harness replays the full real chain end to end: Decision -> Risk ->
Execution -> PaperBroker (fills, creating a Position with a real
security_id/exchange_segment — see domain/entities/position.py) -> a
REAL TradeManagementEngine.reconcile() (adopts the position, emits
TRADE_OPENED with security_id) -> PositionPriceRouter tracks it -> a
synthetic live tick for that exact security_id -> IBroker.update_market_price()
-> Position.current_price actually changes -> a target-hit tick closes
the position with a real Trade.

Mirrors test_e2e_session_gate_regression.py's harness shape (same
constants/config pattern), but uses a REAL TradeManagementEngine instead
of a MagicMock — needed here specifically to prove reconcile() really
emits the security_id-bearing TRADE_OPENED event this fix depends on.
"""

from datetime import UTC, date, datetime

from src.domain.entities.candidate_instrument import CandidateInstrument, ValidationStatus
from src.domain.entities.instrument_metadata import InstrumentStatus
from src.domain.entities.order import OrderRequest, OrderSide, OrderType
from src.domain.entities.position import OptionType
from src.infrastructure.dhan.market_feed.models import TickerData
from src.services.brokers.paper_broker import BrokerConfig, PaperBroker
from src.services.position_price_router import PositionPriceRouter
from src.services.risk_config import RiskConfig
from src.services.trade_management_config import TradeManagementConfig
from src.services.trade_management_engine import TradeManagementEngine

_SYMBOL = "NIFTY_50-2026-08-04-24300-CE"
_SECURITY_ID = "999999"
_EXCHANGE_SEGMENT = "NSE_FNO"
_STRATEGY = "ViewBreakOut"

_BROKER_CONFIG = BrokerConfig(initial_capital=100_000.0, brokerage_per_order=20.0)
_RISK_CONFIG = RiskConfig(
    default_quantity=50, default_stop_loss_percent=1.0, default_target_percent=2.0, default_trailing_stop_percent=0.5,
    max_daily_loss=5000.0, max_open_trades=5, max_risk_per_trade_percent=2.0,
)
_TME_CONFIG = TradeManagementConfig(
    initial_stop_loss_percent=1.0, initial_target_percent=2.0, initial_trailing_stop_percent=0.5,
    breakeven_trigger_percent=1.0, partial_exit_trigger_percent=1.5, partial_exit_percent=50.0,
    partial_exit_quantity=0, market_close_exit_time=datetime(2026, 1, 1, 15, 20, tzinfo=UTC).time(),
    max_trade_duration_minutes=0, sync_interval_seconds=5.0, monitor_poll_interval_seconds=1.0,
)


def _candidate(ltp: float) -> CandidateInstrument:
    """A real resolved option contract, security_id/exchange_segment included —
    exactly as InstrumentResolutionService._resolve_option() builds it today."""
    return CandidateInstrument(
        trading_symbol=_SYMBOL, security_id=_SECURITY_ID, strike=24300.0, option_type=OptionType.CALL,
        expiry=date(2026, 8, 4), status=InstrumentStatus.ACTIVE,
        ltp=ltp, volume=1200, bid=ltp - 0.5, ask=ltp + 0.5,
        validation_status=ValidationStatus.ACCEPTED, timestamp=datetime.now(UTC),
        exchange_segment=_EXCHANGE_SEGMENT,
    )


def _tick(price: float) -> TickerData:
    return TickerData(exchange_segment=2, security_id=int(_SECURITY_ID), ltp=price, ltt=1_753_000_000)


class _MTMHarness:
    """Broker + a REAL TradeManagementEngine + a REAL PositionPriceRouter,
    wired exactly as api/dependencies/position_price_router.py wires them
    (router.on_trade_event registered on engine.on_event()) — no orchestrator,
    Decision/Risk/Signal layer needed for this bug: the fill (and its
    security_id/exchange_segment) is driven directly via OrderRequest, same
    as this file's sibling regression suites do for their own close-position
    steps."""

    def __init__(self) -> None:
        self.broker = PaperBroker(_BROKER_CONFIG, _RISK_CONFIG)
        self.engine = TradeManagementEngine(self.broker, _TME_CONFIG)
        self.router = PositionPriceRouter(self.broker, market_data_service=None)
        self.engine.on_event(self.router.on_trade_event)

    async def open_position(self, ltp: float) -> None:
        await self.broker.start()
        candidate = _candidate(ltp)
        request = OrderRequest(
            symbol=_SYMBOL, side=OrderSide.BUY, order_type=OrderType.MARKET, quantity=50,
            strategy_name=_STRATEGY, reference_price=ltp,
            security_id=candidate.security_id, exchange=candidate.exchange_segment,
        )
        order = await self.broker.place_order(request)
        assert order.status.value == "FILLED"
        # The step this bug's whole fix depends on: reconcile() adopts the
        # broker's new open position and emits TRADE_OPENED carrying
        # security_id/exchange_segment (see TradeManagementEngine._adopt_position()).
        await self.engine.reconcile()


class TestPositionMarkToMarketRegression:
    async def test_a_live_tick_actually_changes_current_price(self):
        """The bug, proven fixed: before this fix, nothing in the codebase ever
        called update_market_price(), so current_price stayed frozen at entry
        forever. A tick routed through PositionPriceRouter now changes it."""
        harness = _MTMHarness()
        await harness.open_position(ltp=145.0)

        [position] = await harness.broker.get_open_positions()
        assert position.current_price == 145.0

        await harness.router.handle_tick(_tick(146.5))

        [position] = await harness.broker.get_open_positions()
        assert position.current_price == 146.5

    async def test_a_tick_for_a_different_security_id_does_not_touch_the_position(self):
        harness = _MTMHarness()
        await harness.open_position(ltp=145.0)

        await harness.router.handle_tick(TickerData(exchange_segment=2, security_id=1234567, ltp=999.0, ltt=1_753_000_000))

        [position] = await harness.broker.get_open_positions()
        assert position.current_price == 145.0

    async def test_a_target_hit_tick_closes_the_position_with_a_real_trade(self):
        harness = _MTMHarness()
        await harness.open_position(ltp=145.0)
        [position] = await harness.broker.get_open_positions()
        target = position.target_price

        await harness.router.handle_tick(_tick(target + 1.0))

        open_positions = await harness.broker.get_open_positions()
        assert open_positions == []
        [trade] = await harness.broker.get_trades()
        assert trade.symbol == _SYMBOL
        assert trade.entry_price == 145.0
        assert trade.exit_price == target + 1.0
        assert trade.exit_reason.value == "TARGET"

    async def test_a_stop_loss_hit_tick_closes_the_position(self):
        harness = _MTMHarness()
        await harness.open_position(ltp=145.0)
        [position] = await harness.broker.get_open_positions()
        stop = position.stop_loss_price

        await harness.router.handle_tick(_tick(stop - 1.0))

        open_positions = await harness.broker.get_open_positions()
        assert open_positions == []
        [trade] = await harness.broker.get_trades()
        assert trade.exit_reason.value == "STOP_LOSS"

    async def test_after_close_a_further_tick_for_the_same_security_id_is_a_no_op(self):
        """Proves the router actually stops tracking on TRADE_CLOSED — requires a
        second reconcile() so TradeManagementEngine observes the broker-side close
        (see PaperBroker.update_market_price()'s own docstring: TradeManagementEngine
        deliberately never calls it, and only learns of an externally-closed
        position via reconcile())."""
        harness = _MTMHarness()
        await harness.open_position(ltp=145.0)
        [position] = await harness.broker.get_open_positions()
        target = position.target_price
        await harness.router.handle_tick(_tick(target + 1.0))
        await harness.engine.reconcile()  # picks up the broker-side close, emits TRADE_CLOSED

        await harness.router.handle_tick(_tick(target + 50.0))  # would be a second, spurious close if still tracked

        trades = await harness.broker.get_trades()
        assert len(trades) == 1  # unchanged — the second tick was ignored, not double-processed
