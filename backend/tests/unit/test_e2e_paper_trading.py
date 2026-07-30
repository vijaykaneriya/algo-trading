"""
tests/unit/test_e2e_paper_trading.py

Paper Trading Readiness — Task 6 (End-to-End Validation). Extends
test_live_strategy_runtime.py::TestCandleWiringEndToEnd one layer
further: real CandleBuilder + synthetic Ticks -> real
BuilderStrategyEvaluator -> real SignalEngine -> real DecisionMonitor ->
real DecisionEngine -> real RiskManager (via TradingOrchestrator's real
event-routing) -> real OrderExecutionEngine -> real PaperBroker, with the
Signal/Decision/Order persistence hooks from Task 2/3 wired in exactly as
production wires them.

TradingOrchestrator.start() is deliberately NOT called — it also drives
broker.start() again, RecoveryService.recover(), MarketDataService.connect(),
and 3 background asyncio loops, none of which are needed or safe to run in
a unit test. Instead this test calls the same two lines start() itself
calls to reach a "trading enabled, events subscribed" state:
_subscribe_events() (pure callback registration, no I/O) and
_trading_enabled = True — the exact mechanism a real PAPER-mode
POST /orchestrator/start already drives in production.
"""

import asyncio
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock

from src.domain.entities.market_session import MarketSession
from src.domain.entities.order import OrderStatus
from src.domain.entities.signal import SignalType, StrategyResult
from src.domain.entities.tick import Tick
from src.domain.entities.timeframe import Timeframe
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

_SYMBOL = "NIFTY"

_VWAP_ABOVE_DEFINITION = {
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
    """Waits out the real asyncio.create_task() chain (signal->decision->risk->execution,
    each hop scheduling the next) until nothing is left pending."""
    for _ in range(50):
        pending = [t for t in asyncio.all_tasks() if not t.done() and t is not asyncio.current_task()]
        if not pending:
            return
        await asyncio.gather(*pending)
    raise AssertionError("event chain did not drain")


class _Harness:
    def __init__(self, session_factory):
        self.persistence = PersistenceService(session_factory)
        self.session_factory = session_factory

        self.manager = StrategyManager()
        self.signal_engine = SignalEngine()
        self.candle_builder = CandleBuilder(timeframes=[Timeframe.ONE_MINUTE])
        self.runtime = LiveStrategyRuntime(
            self.manager, IndicatorService(), self.signal_engine, self.candle_builder, timeframe=Timeframe.ONE_MINUTE
        )
        self.runtime.register("MyStrategy", definition=_VWAP_ABOVE_DEFINITION, symbol=_SYMBOL)

        # Mirrors api/dependencies/signal_engine.py's production persistence hook exactly.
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

        self.decision_monitor = DecisionMonitor(self.signal_engine, self.decision_engine, persistence=self.persistence)

        self.risk_manager = RiskManager([MaxQuantityRule(_RISK_MANAGER_CONFIG)], _RISK_MANAGER_CONFIG)
        self.order_execution_engine = OrderExecutionEngine(self.broker, self._exec_config())

        scanner_engine = MagicMock(get_candidates=MagicMock(return_value=[MagicMock(trading_symbol=_SYMBOL, ltp=100.0)]))
        market_context_engine = MagicMock(get_current=MagicMock(return_value=None))

        self.orchestrator = TradingOrchestrator(
            broker=self.broker,
            recovery_service=MagicMock(),
            monitors={},
            decision_engine=self.decision_engine,
            risk_manager=self.risk_manager,
            order_execution_engine=self.order_execution_engine,
            trade_management_engine=MagicMock(),
            market_context_engine=market_context_engine,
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
        # Mirrors real production sequencing: StrategyRegistryService.create_strategy()
        # already persists a StrategyModel row when a strategy is authored, well before
        # deployment ever starts generating live signals (see strategy_registry_service.py).
        # Pre-seeding here (rather than letting Signal/Decision/Order persistence race to
        # create it) matches that real ordering.
        await self.persistence.create_strategy("MyStrategy", description=None, category="general", definition=_VWAP_ABOVE_DEFINITION)

        await self.broker.start()
        await self.decision_monitor.start()
        # Mirrors TradingOrchestrator.start()'s own two lines, skipping
        # everything else start() does (broker/recovery/market-data/monitors
        # /background loops) — see module docstring.
        self.orchestrator._subscribe_events()  # noqa: SLF001
        self.orchestrator._trading_enabled = True  # noqa: SLF001

    def feed_bullish_candles(self) -> None:
        base = datetime(2026, 1, 1, 9, 15, tzinfo=UTC)
        self.candle_builder.process_tick(Tick(symbol=_SYMBOL, exchange="NSE_EQ", price=90, volume=1000, timestamp=base))
        self.candle_builder.process_tick(Tick(symbol=_SYMBOL, exchange="NSE_EQ", price=118, volume=1000, timestamp=base + timedelta(minutes=1)))
        self.candle_builder.process_tick(Tick(symbol=_SYMBOL, exchange="NSE_EQ", price=118, volume=1000, timestamp=base + timedelta(minutes=2)))


class TestFullPaperTradingChain:
    async def test_a_candle_signal_flows_all_the_way_to_a_filled_paper_order(self, session_factory):
        harness = _Harness(session_factory)
        await harness.start()

        received_signals: list[StrategyResult] = []
        harness.signal_engine.on_signal(received_signals.append)

        harness.feed_bullish_candles()
        await _drain_tasks()

        # Step 1-2: Tick -> Candle -> Strategy -> Signal
        assert len(received_signals) == 1
        assert received_signals[0].signal.signal_type is SignalType.BUY_CALL

        # Step 3: Signal persisted
        async with UnitOfWork(session_factory) as uow:
            signal_rows = await uow.signals.list_by_symbol(_SYMBOL)
        assert len(signal_rows) == 1
        assert signal_rows[0].strategy_name == "MyStrategy"

        # Step 4: Decision made (APPROVED — fresh symbol, no existing position) and persisted
        async with UnitOfWork(session_factory) as uow:
            decision_rows = await uow.decisions.list_by_symbol(_SYMBOL)
        assert len(decision_rows) == 1
        assert decision_rows[0].status == "APPROVED"
        assert decision_rows[0].strategy_id is not None

        # Step 5: Risk validated (RiskManager real events routed the decision through
        # to execution — no direct assertion needed here, proven by Step 6/7 below).

        # Step 6-7: Order executed against PaperBroker and persisted
        orders = await harness.broker.get_orders()
        assert len(orders) == 1
        assert orders[0].status == OrderStatus.FILLED
        assert orders[0].symbol == _SYMBOL

        async with UnitOfWork(session_factory) as uow:
            order_rows = await uow.orders.list_by_symbol(_SYMBOL)
        assert len(order_rows) == 1
        assert order_rows[0].status == OrderStatus.FILLED.value
        assert order_rows[0].strategy_id is not None
        assert order_rows[0].decision_id is None  # documented scope boundary — see persistence_service.record_order()

        # Step 8: Paper Broker position open
        positions = await harness.broker.get_open_positions()
        assert len(positions) == 1
        assert positions[0].symbol == _SYMBOL

        # Step 9: Trade — close the position directly to prove the Trade
        # layer records a real trade once a position is closed.
        from src.domain.entities.order import OrderRequest, OrderSide, OrderType

        close_request = OrderRequest(
            symbol=_SYMBOL, side=OrderSide.SELL, order_type=OrderType.MARKET, quantity=50,
            strategy_name="MyStrategy", reference_price=118.0,
        )
        close_order = await harness.broker.place_order(close_request)
        assert close_order.status == OrderStatus.FILLED

        trades = await harness.broker.get_trades()
        assert len(trades) == 1
        assert trades[0].symbol == _SYMBOL

    async def test_orchestrator_metrics_reflect_the_auto_submitted_order(self, session_factory):
        harness = _Harness(session_factory)
        await harness.start()

        harness.feed_bullish_candles()
        await _drain_tasks()

        metrics = harness.orchestrator.get_metrics()
        assert metrics["orders_auto_submitted"] == 1
