"""
tests/unit/test_e2e_session_gate_regression.py

Replays the exact conditions of the 2026-07-29 production incident end to
end: a "ViewBreakOut" strategy on NIFTY_50 generates a BUY_CALL signal
while MarketContextEngine reports session=MORNING, trading_window=ALLOWED
— precisely what MarketContextEngine.refresh logged in production at
2026-07-29 04:35:27 and 04:40:25 UTC (09:35/10:10 IST), the same window
in which real ViewBreakOut decisions were approved (confidence 65.43-
66.46) and then dropped by TradingOrchestrator._on_decision_event with
"ignored — session=MARKET_CLOSED", because resolve_session_state() had
no branch for MarketSession.MORNING and fell into a MARKET_CLOSED
catch-all meant only for POST_MARKET (fixed in
domain/entities/trading_session.py).

Harness mirrors test_e2e_paper_trading.py::_Harness (real CandleBuilder ->
BuilderStrategyEvaluator -> SignalEngine -> DecisionMonitor -> DecisionEngine
-> real TradingOrchestrator event-routing -> real RiskManager ->
OrderExecutionEngine -> PaperBroker), but additionally drives
TradingOrchestrator._update_session() from a real MORNING/ALLOWED
ContextSnapshot — the exact call that was silently miscomputing
MARKET_CLOSED before the fix — instead of leaving session_state at its
default None (which bypasses the gate entirely and would hide this bug,
as test_e2e_paper_trading.py's harness does).
"""

import asyncio
from datetime import UTC, date, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock

import pytest

from src.domain.entities.candidate_instrument import CandidateInstrument, ValidationStatus
from src.domain.entities.expiry_context import ExpiryContext, ExpiryContextType
from src.domain.entities.instrument_metadata import InstrumentStatus
from src.domain.entities.market_session import MarketSession, TradingWindowStatus
from src.domain.entities.order import OrderStatus
from src.domain.entities.position import OptionType
from src.domain.entities.signal import SignalType, StrategyResult
from src.domain.entities.tick import Tick
from src.domain.entities.timeframe import Timeframe
from src.domain.entities.trading_session import TradingSessionState
from src.infrastructure.database.unit_of_work import UnitOfWork
from src.services.brokers.paper_broker import BrokerConfig, PaperBroker
from src.services.candle_builder import CandleBuilder
from src.services.confidence_scorer import ConfidenceScorer
from src.services.decision_cache import DecisionCache
from src.services.decision_configuration import DecisionConfiguration
from src.services.decision_engine import DecisionEngine
from src.services.decision_monitor import DecisionMonitor
from src.services.decision_pipeline import DecisionPipeline
from src.services.decision_publisher import DecisionPublisher
from src.services.decision_rules.existing_position_rule import ExistingPositionRule
from src.services.decision_validator import DecisionValidator
from src.services.indicator_service import IndicatorService
from src.services.instrument_resolution_service import ResolutionOutcome
from src.services.live_strategy_runtime import LiveStrategyRuntime
from src.services.order_execution_engine import OrderExecutionEngine
from src.services.orchestrator_config import OrchestratorConfig
from src.services.persistence_service import PersistenceService
from src.services.risk_config import RiskConfig
from src.services.risk_manager import RiskManager
from src.services.risk_manager_config import RiskManagerConfig
from src.services.risk_rules.trade_size_rules import MaxQuantityRule
from src.services.signal_engine import SignalEngine
from src.services.strategy_manager import StrategyManager
from src.services.trading_orchestrator import TradingOrchestrator

_SYMBOL = "NIFTY_50"
_STRATEGY_NAME = "ViewBreakOut"

_VIEWBREAKOUT_DEFINITION = {
    "entry_rules": {"operator": "AND", "blocks": [{"id": "e1", "type": "VWAP", "enabled": True, "order": 0, "params": {"direction": "ABOVE"}}]},
    "confirmation_rules": {"operator": "AND", "blocks": []},
    "exit_rules": {"blocks": []},
}

_BROKER_CONFIG = BrokerConfig(initial_capital=100_000.0, brokerage_per_order=20.0)
_RISK_CONFIG = RiskConfig(
    default_quantity=50, default_stop_loss_percent=1.0, default_target_percent=2.0, default_trailing_stop_percent=0.5,
    max_daily_loss=5000.0, max_open_trades=5, max_risk_per_trade_percent=2.0,
)
_DECISION_CONFIG = DecisionConfiguration(
    min_confidence_score=0.0, cooldown_seconds=0.0, duplicate_window_seconds=0.0,
    allowed_sessions=frozenset(MarketSession), max_pending_decisions=100, stale_data_max_age_seconds=3600.0,
    decision_cache_ttl_seconds=300.0, history_max_size=100,
    weight_strategy_confidence=1.0, weight_scanner_score=1.0, weight_context_score=1.0, weight_data_freshness=1.0,
)
_RISK_MANAGER_CONFIG = RiskManagerConfig(
    max_open_positions=5, max_daily_loss=5000.0, max_risk_per_trade_percent=2.0, max_quantity=100,
    cooldown_minutes=1, max_daily_trades=10,
    trading_hours_start=datetime(2026, 1, 1, 9, 15, tzinfo=UTC).time(), trading_hours_end=datetime(2026, 1, 1, 15, 30, tzinfo=UTC).time(),
    market_open_time=datetime(2026, 1, 1, 9, 15, tzinfo=UTC).time(), market_close_time=datetime(2026, 1, 1, 15, 30, tzinfo=UTC).time(),
    market_trading_days=frozenset({0, 1, 2, 3, 4}),
)
_ORCHESTRATOR_CONFIG = OrchestratorConfig(
    auto_start=False, auto_recovery=False, shutdown_timeout_seconds=5, health_check_interval_seconds=30,
    reconnect_interval_seconds=5, max_retry_count=3, session_poll_interval_seconds=5,
    auto_route_decisions=True, default_order_quantity=50, default_stop_loss_percent=1.0,
    auto_wire_market_data=False, live_signal_timeframe="1m",
    live_signal_ema_fast_period=9, live_signal_ema_slow_period=21, live_signal_rsi_period=14, live_signal_max_candle_history=100,
)


async def _drain_tasks() -> None:
    for _ in range(50):
        pending = [t for t in asyncio.all_tasks() if not t.done() and t is not asyncio.current_task()]
        if not pending:
            return
        await asyncio.gather(*pending)
    raise AssertionError("event chain did not drain")


class _MorningSnapshot:
    """Stand-in for the real ContextSnapshot MarketContextEngine.get_current()
    returns — only the two fields resolve_session_state()/TradingOrchestrator
    read. session=MORNING, trading_window=ALLOWED reproduces exactly what
    MarketContextEngine.refresh logged in production at 2026-07-29 04:35:27
    and 04:40:25 UTC (09:35/10:10 IST) when ViewBreakOut's decisions were
    wrongly dropped."""

    session = MarketSession.MORNING
    trading_window = TradingWindowStatus.ALLOWED
    # build_risk_context() (called from the same _route_decision_to_risk() hop
    # this test is exercising) also reads expiry_context off whatever
    # market_context_engine.get_current() returns.
    expiry_context = ExpiryContext(expiry_type=ExpiryContextType.NORMAL_DAY, expiry_date=None, days_to_expiry=None)


class _Harness:
    def __init__(self, session_factory, *, scanner_candidates=None, resolution_service=None, strategy_registry=None):
        self.persistence = PersistenceService(session_factory)
        self.session_factory = session_factory

        self.manager = StrategyManager()
        self.signal_engine = SignalEngine()
        self.candle_builder = CandleBuilder(timeframes=[Timeframe.ONE_MINUTE])
        self.runtime = LiveStrategyRuntime(
            self.manager, IndicatorService(), self.signal_engine, self.candle_builder, timeframe=Timeframe.ONE_MINUTE
        )
        self.runtime.register(_STRATEGY_NAME, definition=_VIEWBREAKOUT_DEFINITION, symbol=_SYMBOL)

        def _on_signal_generated(result: StrategyResult) -> None:
            asyncio.create_task(self.persistence.record_signal(result))

        self.signal_engine.on_signal(_on_signal_generated)

        self.broker = PaperBroker(_BROKER_CONFIG, _RISK_CONFIG)

        candidate_source = MagicMock(get_candidates=MagicMock(return_value=[]), get_rejected=MagicMock(return_value=[]))
        context_provider = MagicMock(get_current=MagicMock(return_value=None))
        self.decision_engine = DecisionEngine(
            candidate_source, context_provider, self.broker,
            DecisionValidator(), DecisionPipeline([ExistingPositionRule()]), ConfidenceScorer(),
            DecisionCache(_DECISION_CONFIG.decision_cache_ttl_seconds, _DECISION_CONFIG.history_max_size),
            DecisionPublisher(), _DECISION_CONFIG,
        )

        self.decision_monitor = DecisionMonitor(
            self.signal_engine, self.decision_engine, persistence=self.persistence,
            strategy_registry=strategy_registry, resolution_service=resolution_service,
        )

        self.risk_manager = RiskManager([MaxQuantityRule(_RISK_MANAGER_CONFIG)], _RISK_MANAGER_CONFIG)
        self.order_execution_engine = OrderExecutionEngine(self.broker, self._exec_config())

        if scanner_candidates is None:
            scanner_candidates = [MagicMock(trading_symbol=_SYMBOL, ltp=100.0)]
        scanner_engine = MagicMock(get_candidates=MagicMock(return_value=scanner_candidates))
        # Real MORNING/ALLOWED snapshot — this is what _update_session() reads
        # via TradingOrchestrator._market_context_engine.get_current() in production.
        self.market_context_engine = MagicMock(get_current=MagicMock(return_value=_MorningSnapshot()))

        self.orchestrator = TradingOrchestrator(
            broker=self.broker,
            recovery_service=MagicMock(),
            monitors={},
            decision_engine=self.decision_engine,
            risk_manager=self.risk_manager,
            order_execution_engine=self.order_execution_engine,
            trade_management_engine=MagicMock(),
            market_context_engine=self.market_context_engine,
            scanner_engine=scanner_engine,
            database_health_check=AsyncMock(return_value={"healthy": True}),
            config=_ORCHESTRATOR_CONFIG,
            persistence=self.persistence,
        )

    @staticmethod
    def _exec_config():
        from src.services.execution_configuration import ExecutionConfiguration

        return ExecutionConfiguration(retry_count=1, retry_delay_seconds=0.0, execution_timeout_seconds=5.0, polling_interval_seconds=0.1, history_max_size=100)

    async def start(self) -> None:
        await self.persistence.create_strategy(_STRATEGY_NAME, description=None, category="general", definition=_VIEWBREAKOUT_DEFINITION)

        await self.broker.start()
        await self.decision_monitor.start()
        self.orchestrator._subscribe_events()  # noqa: SLF001
        self.orchestrator._trading_enabled = True  # noqa: SLF001
        # The call that was silently computing MARKET_CLOSED for MORNING before
        # the resolve_session_state() fix — exercising it for real, not bypassing
        # it by leaving _session_state at its default None like the happy-path
        # e2e harness does.
        self.orchestrator._update_session()  # noqa: SLF001

    def feed_bullish_candles(self) -> None:
        base = datetime(2026, 1, 1, 9, 15, tzinfo=UTC)
        self.candle_builder.process_tick(Tick(symbol=_SYMBOL, exchange="NSE_EQ", price=90, volume=1000, timestamp=base))
        self.candle_builder.process_tick(Tick(symbol=_SYMBOL, exchange="NSE_EQ", price=118, volume=1000, timestamp=base + timedelta(minutes=1)))
        self.candle_builder.process_tick(Tick(symbol=_SYMBOL, exchange="NSE_EQ", price=118, volume=1000, timestamp=base + timedelta(minutes=2)))


class TestSessionGateRegression:
    async def test_morning_session_now_resolves_to_trading_active(self, session_factory):
        """The exact bug: before the fix this was MARKET_CLOSED."""
        harness = _Harness(session_factory)
        await harness.start()

        assert harness.orchestrator.session_state is TradingSessionState.TRADING_ACTIVE
        assert harness.orchestrator.session_state.allows_new_entries is True

    async def test_viewbreakout_decision_during_morning_session_now_reaches_order_and_trade(self, session_factory):
        harness = _Harness(session_factory)
        await harness.start()

        received_signals: list[StrategyResult] = []
        harness.signal_engine.on_signal(received_signals.append)

        # Signal Generated
        harness.feed_bullish_candles()
        await _drain_tasks()

        assert len(received_signals) == 1
        assert received_signals[0].signal.signal_type is SignalType.BUY_CALL
        assert received_signals[0].strategy_name == _STRATEGY_NAME

        # DecisionRequest -> DecisionEngine.evaluate() -> DecisionResult(APPROVED), persisted
        async with UnitOfWork(session_factory) as uow:
            decision_rows = await uow.decisions.list_by_symbol(_SYMBOL)
        assert len(decision_rows) == 1
        assert decision_rows[0].status == "APPROVED"
        assert decision_rows[0].strategy_name == _STRATEGY_NAME

        # TradingOrchestrator received DECISION_APPROVED and did NOT drop it at
        # the session gate this time (session_state=TRADING_ACTIVE, not
        # MARKET_CLOSED) -> RiskManager.validate() -> OrderExecutionEngine.execute()
        # -> PaperBroker.place_order(), proven by the FILLED order below.
        orders = await harness.broker.get_orders()
        assert len(orders) == 1
        assert orders[0].status == OrderStatus.FILLED
        assert orders[0].symbol == _SYMBOL

        async with UnitOfWork(session_factory) as uow:
            order_rows = await uow.orders.list_by_symbol(_SYMBOL)
        assert len(order_rows) == 1
        assert order_rows[0].status == OrderStatus.FILLED.value

        positions = await harness.broker.get_open_positions()
        assert len(positions) == 1
        assert positions[0].symbol == _SYMBOL

        metrics = harness.orchestrator.get_metrics()
        assert metrics["orders_auto_submitted"] == 1

        # Trade — close the position to prove the Trade layer records a real
        # trade once the auto-submitted position is closed.
        from src.domain.entities.order import OrderRequest, OrderSide, OrderType

        close_request = OrderRequest(
            symbol=_SYMBOL, side=OrderSide.SELL, order_type=OrderType.MARKET, quantity=50,
            strategy_name=_STRATEGY_NAME, reference_price=118.0,
        )
        close_order = await harness.broker.place_order(close_request)
        assert close_order.status == OrderStatus.FILLED

        trades = await harness.broker.get_trades()
        assert len(trades) == 1
        assert trades[0].symbol == _SYMBOL


_RESOLVED_SYMBOL = "NIFTY_50-2026-08-04-24300-CE"


def _resolved_option_candidate(ltp: float) -> CandidateInstrument:
    """A real resolved option contract, exactly as InstrumentResolutionService._resolve_option()
    builds it from a live Dhan option-chain response — ltp=match.last_price, not a scanner guess."""
    return CandidateInstrument(
        trading_symbol=_RESOLVED_SYMBOL, security_id="999999", strike=24300.0, option_type=OptionType.CALL,
        expiry=date(2026, 8, 4), status=InstrumentStatus.ACTIVE,
        ltp=ltp, volume=1200, bid=ltp - 0.5, ask=ltp + 0.5,
        validation_status=ValidationStatus.ACCEPTED, timestamp=datetime.now(UTC),
    )


class TestZeroReferencePriceRegression:
    """2026-07-29 second incident, same day: every live order filled at price=0.0
    because TradingOrchestrator._reference_price_for() only ever consulted
    ScannerEngine.get_candidates() — which the Spread Filter had emptied for
    every one of 328 consecutive scans that day (100% rejected, every cycle).
    DecisionEngine had already resolved a real LTP for the exact instrument
    (InstrumentResolutionService's live option-chain fetch) and simply never
    carried it forward onto DecisionResult. Fixed by adding
    DecisionResult.reference_price (populated in DecisionEngine._build_result())
    and having TradingOrchestrator._reference_price_for() prefer it over the
    scanner pool.

    This harness reproduces the exact failure condition — scanner_candidates=[]
    (today's real 0-accepted state) plus a real resolved option contract with a
    real LTP (today's real resolution-service state) — and replays ViewBreakOut
    end to end through it.
    """

    def _strategy_registry(self):
        strategy = MagicMock(builder_definition={"market_selection": {"underlying": "NIFTY_50", "trading_instrument": "OPTIONS"}})
        return MagicMock(get_strategy=AsyncMock(return_value=strategy))

    def _resolution_service(self, ltp: float):
        outcome = ResolutionOutcome(candidate=_resolved_option_candidate(ltp), underlying_code="NIFTY_50")
        return MagicMock(resolve=AsyncMock(return_value=outcome))

    async def test_reference_price_is_positive_even_with_an_empty_scanner_pool(self, session_factory):
        harness = _Harness(
            session_factory,
            scanner_candidates=[],  # today's real condition: 0 accepted candidates, every scan
            resolution_service=self._resolution_service(ltp=145.0),
            strategy_registry=self._strategy_registry(),
        )
        await harness.start()

        harness.feed_bullish_candles()
        await _drain_tasks()

        orders = await harness.broker.get_orders()
        assert len(orders) == 1
        assert orders[0].symbol == _RESOLVED_SYMBOL

        # Filled Price > 0 — sourced from the resolved candidate's LTP, not the empty scanner pool
        assert orders[0].status == OrderStatus.FILLED
        assert orders[0].filled_price is not None
        assert orders[0].filled_price > 0
        assert orders[0].filled_price == 145.0

        # Entry Price > 0, Target > Entry, Stop Loss < Entry
        positions = await harness.broker.get_open_positions()
        assert len(positions) == 1
        position = positions[0]
        assert position.entry_price > 0
        assert position.entry_price == 145.0
        assert position.target_price > position.entry_price
        assert position.stop_loss_price < position.entry_price

        # A price update at a realistic level (not 0.0, so it doesn't trivially
        # satisfy `price >= target_price` the instant the position opens) leaves
        # the position open rather than force-closing it as a spurious TARGET hit.
        closed = await harness.broker.update_market_price(_RESOLVED_SYMBOL, 146.0)
        assert closed == []
        still_open = await harness.broker.get_open_positions()
        assert len(still_open) == 1

        # Exit Price > 0 once the target is genuinely reached
        target_hits = await harness.broker.update_market_price(_RESOLVED_SYMBOL, position.target_price + 1.0)
        assert len(target_hits) == 1
        trade = target_hits[0]
        assert trade.entry_price == 145.0
        assert trade.exit_price > 0
        assert trade.exit_price == position.target_price + 1.0

    async def test_scanner_ltp_is_still_used_when_no_resolved_candidate_exists(self, session_factory):
        """Backward compatible: a strategy with no market_selection (no resolution
        configured at all, e.g. the legacy Demo strategy) still gets a real price —
        the pre-existing scanner-pool fallback — proving this fix didn't remove that path."""
        harness = _Harness(session_factory, scanner_candidates=[MagicMock(trading_symbol=_SYMBOL, ltp=112.0)])
        await harness.start()

        harness.feed_bullish_candles()
        await _drain_tasks()

        orders = await harness.broker.get_orders()
        assert len(orders) == 1
        assert orders[0].filled_price == 112.0
