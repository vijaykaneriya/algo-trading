"""
tests/unit/test_decision_monitor.py

New baseline test file for DecisionMonitor — none existed before this
step. Covers its core signal-routing responsibility plus the Paper
Trading Readiness persistence addition. DecisionEngine is mocked here
(its own real behavior is covered by test_decision_engine.py's smoke
tests) — this file is about DecisionMonitor's own routing/filtering/
persistence-call logic, not re-verifying DecisionEngine's internals.
"""

import asyncio
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock

from src.domain.entities.candidate_instrument import CandidateInstrument, ValidationStatus
from src.domain.entities.decision import DecisionRequest, DecisionStatus
from src.domain.entities.decision_result import DecisionResult
from src.domain.entities.instrument_metadata import InstrumentStatus
from src.domain.entities.interval import CandleInterval
from src.domain.entities.position import OptionType
from src.domain.entities.signal import Signal, SignalType, StrategyResult
from src.services.decision_monitor import DecisionMonitor
from src.services.index_underlying_registry import IndexUnderlyingRegistry
from src.services.instrument_resolution_service import ResolutionOutcome
from src.services.signal_engine import SignalEngine


def _result(signal_type: SignalType = SignalType.BUY_CALL, strategy_name: str = "MyStrategy", symbol: str = "NIFTY24JAN25000CE") -> StrategyResult:
    signal = Signal(
        signal_type=signal_type, symbol=symbol, timeframe=CandleInterval.FIVE_MINUTE,
        timestamp=datetime(2026, 1, 1, tzinfo=UTC), reason=["test"],
    )
    return StrategyResult(strategy_name=strategy_name, signal=signal)


def _decision_result(status: DecisionStatus = DecisionStatus.APPROVED) -> DecisionResult:
    return DecisionResult(
        status=status, instrument="NIFTY24JAN25000CE", underlying="NIFTY", expiry=None, strike=None, option_type=None,
        signal_direction=SignalType.BUY_CALL, strategy_name="MyStrategy", decision_timestamp=datetime(2026, 1, 1, tzinfo=UTC),
        decision_reasons=[], confidence_score=70.0,
    )


async def _drain_tasks() -> None:
    """_on_signal schedules asyncio.create_task — let it actually run before asserting."""
    await asyncio.sleep(0)
    await asyncio.sleep(0)


class TestRouting:
    async def test_hold_signal_is_never_routed(self):
        engine = AsyncMock()
        monitor = DecisionMonitor(SignalEngine(), engine)
        await monitor.start()

        monitor._on_signal(_result(SignalType.HOLD))
        await _drain_tasks()

        engine.evaluate.assert_not_awaited()

    async def test_non_hold_signal_is_routed_when_running(self):
        engine = AsyncMock()
        engine.evaluate.return_value = _decision_result()
        monitor = DecisionMonitor(SignalEngine(), engine)
        await monitor.start()

        monitor._on_signal(_result())
        await _drain_tasks()

        engine.evaluate.assert_awaited_once()
        request: DecisionRequest = engine.evaluate.await_args.args[0]
        assert request.strategy_name == "MyStrategy"
        assert request.symbol == "NIFTY24JAN25000CE"
        assert request.signal_type == SignalType.BUY_CALL

    async def test_signal_is_not_routed_before_start(self):
        engine = AsyncMock()
        monitor = DecisionMonitor(SignalEngine(), engine)

        monitor._on_signal(_result())
        await _drain_tasks()

        engine.evaluate.assert_not_awaited()


class TestPersistence:
    async def test_records_the_decision_when_persistence_is_configured(self):
        engine = AsyncMock()
        result = _decision_result()
        engine.evaluate.return_value = result
        persistence = AsyncMock()
        monitor = DecisionMonitor(SignalEngine(), engine, persistence=persistence)
        await monitor.start()

        monitor._on_signal(_result())
        await _drain_tasks()

        persistence.record_decision.assert_awaited_once()
        request, recorded_result = persistence.record_decision.await_args.args
        assert request.strategy_name == "MyStrategy"
        assert recorded_result is result

    async def test_no_persistence_configured_is_fine(self):
        """Backward compatible — matches every other optional collaborator in this codebase."""
        engine = AsyncMock()
        engine.evaluate.return_value = _decision_result()
        monitor = DecisionMonitor(SignalEngine(), engine)  # no persistence=
        await monitor.start()

        monitor._on_signal(_result())
        await _drain_tasks()  # must not raise

    async def test_a_persistence_failure_does_not_break_routing(self):
        engine = AsyncMock()
        engine.evaluate.return_value = _decision_result()
        persistence = AsyncMock()
        persistence.record_decision.side_effect = RuntimeError("db down")
        monitor = DecisionMonitor(SignalEngine(), engine, persistence=persistence)
        await monitor.start()

        monitor._on_signal(_result())
        await _drain_tasks()  # must not raise, even though record_decision blew up

        engine.evaluate.assert_awaited_once()


def _strategy_view(market_selection: dict | None) -> MagicMock:
    view = MagicMock()
    view.builder_definition = {"market_selection": market_selection} if market_selection is not None else None
    return view


def _real_candidate() -> CandidateInstrument:
    return CandidateInstrument(
        trading_symbol="NIFTY_50-2026-07-30-25000-CE", security_id="999", strike=25000.0, option_type=OptionType.CALL,
        expiry=datetime(2026, 7, 30).date(), status=InstrumentStatus.ACTIVE, ltp=120.0, volume=1000, bid=119.0, ask=121.0,
        validation_status=ValidationStatus.ACCEPTED, timestamp=datetime.now(UTC),
    )


class TestInstrumentResolution:
    """Instrument Selection & Option Resolution Framework — resolution runs before
    DecisionRequest is built. Fixes the bug where a raw underlying symbol never matched a
    real scanner candidate (see test_decision_engine.py::TestResolvedCandidateFix for the
    DecisionEngine-level proof; this file covers DecisionMonitor's own wiring/routing)."""

    async def test_a_resolved_options_candidate_reaches_decision_request(self):
        engine = AsyncMock()
        engine.evaluate.return_value = _decision_result()
        registry = AsyncMock()
        registry.get_strategy.return_value = _strategy_view({"underlying": "NIFTY_50", "trading_instrument": "OPTIONS"})
        resolution = AsyncMock()
        candidate = _real_candidate()
        resolution.resolve.return_value = ResolutionOutcome(candidate=candidate, underlying_code="NIFTY_50")
        monitor = DecisionMonitor(SignalEngine(), engine, strategy_registry=registry, resolution_service=resolution)
        await monitor.start()

        monitor._on_signal(_result())
        await _drain_tasks()

        engine.evaluate.assert_awaited_once()
        request: DecisionRequest = engine.evaluate.await_args.args[0]
        assert request.symbol == candidate.trading_symbol
        assert request.resolved_candidate is candidate
        assert request.is_option_trade is True
        assert request.underlying == "NIFTY_50"

    async def test_underlying_mode_sets_is_option_trade_false_and_keeps_the_candle_symbol(self):
        engine = AsyncMock()
        engine.evaluate.return_value = _decision_result()
        registry = AsyncMock()
        registry.get_strategy.return_value = _strategy_view({"underlying": "NIFTY_50", "trading_instrument": "UNDERLYING"})
        resolution = AsyncMock()
        resolution.resolve.return_value = ResolutionOutcome(candidate=None, underlying_code="NIFTY_50")
        monitor = DecisionMonitor(SignalEngine(), engine, strategy_registry=registry, resolution_service=resolution)
        await monitor.start()

        monitor._on_signal(_result())
        await _drain_tasks()

        engine.evaluate.assert_awaited_once()
        request: DecisionRequest = engine.evaluate.await_args.args[0]
        assert request.symbol == "NIFTY24JAN25000CE"  # unchanged — the candle-feed instrument, not a resolved option
        assert request.resolved_candidate is None
        assert request.is_option_trade is False

    async def test_a_skipped_resolution_never_reaches_decision_engine(self):
        engine = AsyncMock()
        registry = AsyncMock()
        registry.get_strategy.return_value = _strategy_view({"underlying": "NIFTY_50", "trading_instrument": "OPTIONS", "option_direction": "PUT_ONLY"})
        resolution = AsyncMock()
        resolution.resolve.return_value = ResolutionOutcome(underlying_code="NIFTY_50", skipped_reason="Option Direction filtered out a BUY_CALL signal")
        monitor = DecisionMonitor(SignalEngine(), engine, strategy_registry=registry, resolution_service=resolution)
        await monitor.start()

        monitor._on_signal(_result())
        await _drain_tasks()

        engine.evaluate.assert_not_awaited()

    async def test_a_failed_resolution_never_reaches_decision_engine(self):
        """The whole point of this framework: Decision Engine must never receive a signal
        whose instrument couldn't be resolved to something real."""
        engine = AsyncMock()
        registry = AsyncMock()
        registry.get_strategy.return_value = _strategy_view({"underlying": "NIFTY_50", "trading_instrument": "OPTIONS"})
        resolution = AsyncMock()
        resolution.resolve.return_value = ResolutionOutcome(underlying_code="NIFTY_50", failure_reason="No real contract found")
        monitor = DecisionMonitor(SignalEngine(), engine, strategy_registry=registry, resolution_service=resolution)
        await monitor.start()

        monitor._on_signal(_result())
        await _drain_tasks()

        engine.evaluate.assert_not_awaited()

    async def test_legacy_raw_symbol_strategy_is_mapped_to_underlying_mode(self):
        """Backward compatibility: an old-style strategy with only market_selection.symbol="13"
        (no underlying_type/underlying/trading_instrument) still resolves — as a direct
        underlying trade against the index that security_id maps to, not left on the broken
        pre-framework path."""
        engine = AsyncMock()
        engine.evaluate.return_value = _decision_result()
        registry = AsyncMock()
        registry.get_strategy.return_value = _strategy_view({"symbol": "13"})
        resolution = AsyncMock()
        resolution.resolve.return_value = ResolutionOutcome(candidate=None, underlying_code="NIFTY_50")
        monitor = DecisionMonitor(
            SignalEngine(), engine, strategy_registry=registry, resolution_service=resolution,
            underlying_registry=IndexUnderlyingRegistry(),
        )
        await monitor.start()

        # A real legacy strategy's candle-feed symbol equals market_selection.symbol exactly
        # (both come from the same LiveStrategyRuntime.register(symbol=...) call) — "13" here,
        # not an options-shaped symbol.
        monitor._on_signal(_result(symbol="13"))
        await _drain_tasks()

        engine.evaluate.assert_awaited_once()
        resolution.resolve.assert_awaited_once()
        market_selection_passed = resolution.resolve.await_args.args[0]
        assert market_selection_passed == {"underlying": "NIFTY_50", "trading_instrument": "UNDERLYING"}
        request: DecisionRequest = engine.evaluate.await_args.args[0]
        assert request.is_option_trade is False

    async def test_no_strategy_registry_configured_preserves_original_behavior(self):
        """Optional collaborator, same as every other one in this codebase — a caller that
        doesn't pass strategy_registry/resolution_service gets today's exact pre-framework
        routing, unchanged."""
        engine = AsyncMock()
        engine.evaluate.return_value = _decision_result()
        monitor = DecisionMonitor(SignalEngine(), engine)  # no strategy_registry=, no resolution_service=
        await monitor.start()

        monitor._on_signal(_result())
        await _drain_tasks()

        request: DecisionRequest = engine.evaluate.await_args.args[0]
        assert request.symbol == "NIFTY24JAN25000CE"
        assert request.resolved_candidate is None
        assert request.is_option_trade is True

    async def test_strategy_with_no_builder_definition_skips_resolution(self):
        """A legacy hardcoded strategy (e.g. Demo) has no builder_definition at all —
        resolution must not touch it."""
        engine = AsyncMock()
        engine.evaluate.return_value = _decision_result()
        registry = AsyncMock()
        registry.get_strategy.return_value = _strategy_view(None)
        resolution = AsyncMock()
        monitor = DecisionMonitor(SignalEngine(), engine, strategy_registry=registry, resolution_service=resolution)
        await monitor.start()

        monitor._on_signal(_result())
        await _drain_tasks()

        resolution.resolve.assert_not_awaited()
        engine.evaluate.assert_awaited_once()
