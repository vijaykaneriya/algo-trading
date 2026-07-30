"""
tests/unit/test_trading_orchestrator.py

Covers TradingOrchestrator.set_broker() — the fix for the PAPER/LIVE
mode-switch wiring gap (see api/v1/routes/broker.py's change-mode route):
the orchestrator captures its broker once at construction, so set_broker()
is the only supported way to swap it afterwards, and only while the
orchestrator is idle.
"""

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock

import pytest

from src.domain.entities.decision import DecisionStatus
from src.domain.entities.decision_result import DecisionResult
from src.domain.entities.execution import ExecutionPhase, ExecutionResult
from src.domain.entities.order import Order, OrderSide, OrderStatus, OrderType
from src.domain.entities.orchestrator_state import OrchestratorState
from src.domain.entities.risk import TradeRequest
from src.domain.entities.signal import SignalType
from src.services.orchestrator_config import OrchestratorConfig
from src.services.trading_orchestrator import SAFE_BROKER_SWITCH_STATES, TradingOrchestrator


def _build_orchestrator(broker, **overrides) -> TradingOrchestrator:
    config = OrchestratorConfig(
        auto_start=False,
        auto_recovery=False,
        shutdown_timeout_seconds=5,
        health_check_interval_seconds=30,
        reconnect_interval_seconds=5,
        max_retry_count=3,
        session_poll_interval_seconds=5,
        auto_route_decisions=False,
        default_order_quantity=1,
        default_stop_loss_percent=1.0,
        auto_wire_market_data=False,
        live_signal_timeframe="5m",
        live_signal_ema_fast_period=9,
        live_signal_ema_slow_period=21,
        live_signal_rsi_period=14,
        live_signal_max_candle_history=100,
    )
    kwargs = dict(
        broker=broker,
        recovery_service=MagicMock(),
        monitors={},
        decision_engine=MagicMock(),
        risk_manager=MagicMock(),
        order_execution_engine=MagicMock(),
        trade_management_engine=MagicMock(),
        market_context_engine=MagicMock(),
        scanner_engine=MagicMock(),
        database_health_check=AsyncMock(return_value={"healthy": True}),
        config=config,
    )
    kwargs.update(overrides)
    return TradingOrchestrator(**kwargs)


def _make_broker(is_connected: bool):
    broker = MagicMock()
    broker.is_connected = is_connected
    return broker


class TestSetBroker:
    async def test_swaps_broker_when_idle(self):
        orchestrator = _build_orchestrator(_make_broker(is_connected=False))
        assert orchestrator.state is OrchestratorState.READY  # constructor lands here, a safe-switch state

        new_broker = _make_broker(is_connected=True)
        orchestrator.set_broker(new_broker)

        health = await orchestrator.get_health()
        assert health.broker_connected is True

    @pytest.mark.parametrize(
        "unsafe_state",
        [s for s in OrchestratorState if s not in SAFE_BROKER_SWITCH_STATES],
    )
    async def test_rejects_swap_while_not_idle(self, unsafe_state):
        orchestrator = _build_orchestrator(_make_broker(is_connected=False))
        orchestrator._state = unsafe_state  # bypass the transition machinery to pin an unsafe state directly

        with pytest.raises(ValueError, match=unsafe_state.value):
            orchestrator.set_broker(_make_broker(is_connected=True))

        # the original broker must still be in place
        health = await orchestrator.get_health()
        assert health.broker_connected is False


def _execution_result() -> ExecutionResult:
    order = Order(
        order_id="ORD-1", symbol="NIFTY24JAN25000CE", side=OrderSide.BUY, order_type=OrderType.MARKET,
        quantity=50, strategy_name="MyStrategy", status=OrderStatus.FILLED, created_at=datetime(2026, 1, 1, tzinfo=UTC),
    )
    return ExecutionResult(execution_id="EXEC-1", trade_id="TRADE-1", order=order, phase=ExecutionPhase.COMPLETED)


def _trade_request() -> TradeRequest:
    return TradeRequest(
        symbol="NIFTY24JAN25000CE", quantity=50, reference_price=100.0, stop_loss_percent=1.0,
        strategy_name="MyStrategy", signal_timestamp=datetime(2026, 1, 1, tzinfo=UTC), requested_at=datetime(2026, 1, 1, tzinfo=UTC),
    )


class TestRouteRiskToExecutionPersistence:
    """Paper Trading Readiness: automated orders now persist via the same record_order() manual routes already use."""

    async def test_persists_the_auto_submitted_order(self):
        execution_engine = AsyncMock()
        execution_engine.execute.return_value = _execution_result()
        persistence = AsyncMock()
        orchestrator = _build_orchestrator(_make_broker(is_connected=True), order_execution_engine=execution_engine, persistence=persistence)

        await orchestrator._route_risk_to_execution(_trade_request())

        persistence.record_order.assert_awaited_once()
        (order,) = persistence.record_order.await_args.args
        assert order.strategy_name == "MyStrategy"
        assert order.symbol == "NIFTY24JAN25000CE"

    async def test_no_persistence_configured_does_not_break_execution(self):
        """Backward compatible — matches every other optional collaborator in this codebase."""
        execution_engine = AsyncMock()
        execution_engine.execute.return_value = _execution_result()
        orchestrator = _build_orchestrator(_make_broker(is_connected=True), order_execution_engine=execution_engine)  # no persistence=

        await orchestrator._route_risk_to_execution(_trade_request())  # must not raise

        execution_engine.execute.assert_awaited_once()

    async def test_a_persistence_failure_does_not_break_execution(self):
        execution_engine = AsyncMock()
        execution_engine.execute.return_value = _execution_result()
        persistence = AsyncMock()
        persistence.record_order.side_effect = RuntimeError("db down")
        orchestrator = _build_orchestrator(_make_broker(is_connected=True), order_execution_engine=execution_engine, persistence=persistence)

        await orchestrator._route_risk_to_execution(_trade_request())  # must not raise, even though record_order blew up


def _decision_result(reference_price: float | None) -> DecisionResult:
    return DecisionResult(
        status=DecisionStatus.APPROVED, instrument="NIFTY24JAN25000CE", underlying="NIFTY", expiry=None, strike=None,
        option_type=None, signal_direction=SignalType.BUY_CALL, strategy_name="MyStrategy",
        decision_timestamp=datetime(2026, 1, 1, tzinfo=UTC), reference_price=reference_price,
    )


class TestReferencePriceFor:
    """2026-07-29 incident: every live order filled at price=0.0 because
    _reference_price_for() only ever looked in ScannerEngine.get_candidates()
    (the currently ACCEPTED-only shortlist), which was empty all day — the
    Spread Filter rejected 100% of candidates. DecisionEngine had already
    resolved a real LTP for this exact instrument (from InstrumentResolutionService's
    live option-chain fetch) and put it on DecisionResult.reference_price; the
    orchestrator just never looked at it."""

    def test_prefers_the_decision_engines_own_resolved_price(self):
        orchestrator = _build_orchestrator(_make_broker(is_connected=True), scanner_engine=MagicMock(get_candidates=MagicMock(return_value=[])))
        price = orchestrator._reference_price_for(_decision_result(reference_price=142.5))
        assert price == 142.5

    def test_falls_back_to_the_scanner_pool_when_the_decision_has_no_resolved_price(self):
        candidate = MagicMock(trading_symbol="NIFTY24JAN25000CE", ltp=88.0)
        orchestrator = _build_orchestrator(_make_broker(is_connected=True), scanner_engine=MagicMock(get_candidates=MagicMock(return_value=[candidate])))
        price = orchestrator._reference_price_for(_decision_result(reference_price=None))
        assert price == 88.0

    def test_returns_zero_with_a_warning_when_neither_source_has_a_price(self):
        orchestrator = _build_orchestrator(_make_broker(is_connected=True), scanner_engine=MagicMock(get_candidates=MagicMock(return_value=[])))
        price = orchestrator._reference_price_for(_decision_result(reference_price=None))
        assert price == 0.0

    def test_a_zero_resolved_price_falls_back_to_the_scanner_pool_too(self):
        """reference_price=0.0 is treated the same as missing — a real market price is never
        exactly zero, so 0.0 must still trigger the fallback rather than being trusted verbatim."""
        candidate = MagicMock(trading_symbol="NIFTY24JAN25000CE", ltp=88.0)
        orchestrator = _build_orchestrator(_make_broker(is_connected=True), scanner_engine=MagicMock(get_candidates=MagicMock(return_value=[candidate])))
        price = orchestrator._reference_price_for(_decision_result(reference_price=0.0))
        assert price == 88.0
