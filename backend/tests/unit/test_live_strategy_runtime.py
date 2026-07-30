"""
tests/unit/test_live_strategy_runtime.py

Covers LiveStrategyRuntime — Phase 1 (registration/lifecycle/health/
events) and Phase 2 (real CandleBuilder wiring, end-to-end candle-to-
signal flow, fault isolation). Uses real StrategyManager/IndicatorService/
SignalEngine/CandleBuilder (all cheap, pure-Python, no I/O) rather than
mocking them.
"""

from datetime import UTC, datetime, timedelta

from src.domain.entities.candle import Candle
from src.domain.entities.runtime_event import RuntimeEvent, RuntimeEventType
from src.domain.entities.signal import SignalType, StrategyResult
from src.domain.entities.strategy_status import StrategyHealth
from src.domain.entities.tick import Tick
from src.domain.entities.timeframe import Timeframe
from src.services.candle_builder import CandleBuilder
from src.services.indicator_service import IndicatorService
from src.services.live_strategy_runtime import LiveStrategyRuntime, RuntimeState
from src.services.signal_engine import SignalEngine
from src.services.strategy_manager import StrategyManager

_VWAP_ABOVE_DEFINITION = {
    "entry_rules": {"operator": "AND", "blocks": [{"id": "e1", "type": "VWAP", "enabled": True, "order": 0, "params": {"direction": "ABOVE"}}]},
    "confirmation_rules": {"operator": "AND", "blocks": []},
    "exit_rules": {"blocks": []},
}


def _candle(i: int, *, close: float, volume: float = 1000.0) -> Candle:
    ts = datetime(2026, 1, 1, 9, 15, tzinfo=UTC) + timedelta(minutes=i)
    return Candle(timestamp=ts, open=close, high=close, low=close, close=close, volume=volume)


def _definition() -> dict:
    return {
        "entry_rules": {"operator": "AND", "blocks": [{"id": "e1", "type": "RSI", "enabled": True, "order": 0, "params": {"period": 14, "threshold": 30}}]},
        "confirmation_rules": {"operator": "AND", "blocks": []},
        "exit_rules": {"blocks": []},
    }


def _runtime() -> tuple[LiveStrategyRuntime, StrategyManager]:
    manager = StrategyManager()
    runtime = LiveStrategyRuntime(manager, IndicatorService(), SignalEngine(), timeframe=Timeframe.FIVE_MINUTE)
    return runtime, manager


class TestRegister:
    def test_registers_into_strategy_manager(self):
        runtime, manager = _runtime()
        ok = runtime.register("MyStrategy", definition=_definition(), symbol="NIFTY")
        assert ok is True
        assert "MyStrategy" in manager.list_strategies()
        health = runtime.find("MyStrategy")
        assert health is not None
        assert health.symbol == "NIFTY"
        assert health.state == RuntimeState.ACTIVE
        assert health.health == StrategyHealth.HEALTHY

    def test_missing_symbol_returns_false_and_touches_nothing(self):
        runtime, manager = _runtime()
        ok = runtime.register("MyStrategy", definition=_definition(), symbol=None)
        assert ok is False
        assert manager.list_strategies() == []
        assert runtime.find("MyStrategy") is None

    def test_empty_string_symbol_also_returns_false(self):
        runtime, manager = _runtime()
        ok = runtime.register("MyStrategy", definition=_definition(), symbol="")
        assert ok is False
        assert manager.list_strategies() == []

    def test_duplicate_register_is_idempotent(self):
        runtime, manager = _runtime()
        runtime.register("MyStrategy", definition=_definition(), symbol="NIFTY")
        ok = runtime.register("MyStrategy", definition=_definition(), symbol="NIFTY")  # must not raise StrategyManager's ValueError
        assert ok is True
        assert manager.list_strategies() == ["MyStrategy"]


class TestStop:
    def test_removes_from_strategy_manager(self):
        runtime, manager = _runtime()
        runtime.register("MyStrategy", definition=_definition(), symbol="NIFTY")
        runtime.stop("MyStrategy")
        assert manager.list_strategies() == []
        assert runtime.find("MyStrategy") is None

    def test_stop_on_unknown_name_is_a_no_op(self):
        runtime, _ = _runtime()
        runtime.stop("DoesNotExist")  # must not raise


class TestPauseResume:
    def test_pause_does_not_unregister_from_strategy_manager(self):
        runtime, manager = _runtime()
        runtime.register("MyStrategy", definition=_definition(), symbol="NIFTY")
        runtime.pause("MyStrategy")

        assert "MyStrategy" in manager.list_strategies()  # still registered — candle-history warm-up preserved
        health = runtime.find("MyStrategy")
        assert health.state == RuntimeState.PAUSED
        assert health.health == StrategyHealth.WARNING

    def test_resume_reactivates_without_reregistering(self):
        runtime, manager = _runtime()
        runtime.register("MyStrategy", definition=_definition(), symbol="NIFTY")
        original_evaluator = runtime._registrations["MyStrategy"].evaluator  # noqa: SLF001 — verifying instance identity is the whole point
        runtime.pause("MyStrategy")
        runtime.resume("MyStrategy")

        assert runtime.find("MyStrategy").state == RuntimeState.ACTIVE
        assert runtime._registrations["MyStrategy"].evaluator is original_evaluator  # noqa: SLF001

    def test_pause_resume_on_unknown_name_is_a_no_op(self):
        runtime, _ = _runtime()
        runtime.pause("DoesNotExist")
        runtime.resume("DoesNotExist")


class TestFindAllActive:
    def test_excludes_paused_and_stopped(self):
        runtime, _ = _runtime()
        runtime.register("Alpha", definition=_definition(), symbol="NIFTY")
        runtime.register("Beta", definition=_definition(), symbol="BANKNIFTY")
        runtime.pause("Beta")

        active = runtime.find_all_active()

        assert [h.strategy_name for h in active] == ["Alpha"]

    def test_get_all_health_includes_paused(self):
        runtime, _ = _runtime()
        runtime.register("Alpha", definition=_definition(), symbol="NIFTY")
        runtime.pause("Alpha")

        all_health = runtime.get_all_health()

        assert len(all_health) == 1
        assert all_health[0].state == RuntimeState.PAUSED


class TestEvents:
    def test_register_emits_registered_and_started(self):
        runtime, _ = _runtime()
        events: list[RuntimeEvent] = []
        runtime.on_event(events.append)

        runtime.register("MyStrategy", definition=_definition(), symbol="NIFTY")

        assert [e.event_type for e in events] == [RuntimeEventType.STRATEGY_REGISTERED, RuntimeEventType.STRATEGY_STARTED]

    def test_recovery_register_emits_recovered_only(self):
        runtime, _ = _runtime()
        events: list[RuntimeEvent] = []
        runtime.on_event(events.append)

        runtime.register("MyStrategy", definition=_definition(), symbol="NIFTY", is_recovery=True)

        assert [e.event_type for e in events] == [RuntimeEventType.STRATEGY_RECOVERED]

    def test_stop_pause_resume_emit_their_own_events(self):
        runtime, _ = _runtime()
        runtime.register("MyStrategy", definition=_definition(), symbol="NIFTY")
        events: list[RuntimeEvent] = []
        runtime.on_event(events.append)

        runtime.pause("MyStrategy")
        runtime.resume("MyStrategy")
        runtime.stop("MyStrategy")

        assert [e.event_type for e in events] == [
            RuntimeEventType.STRATEGY_PAUSED,
            RuntimeEventType.STRATEGY_RESUMED,
            RuntimeEventType.STRATEGY_STOPPED,
        ]

    def test_missing_symbol_register_emits_nothing(self):
        runtime, _ = _runtime()
        events: list[RuntimeEvent] = []
        runtime.on_event(events.append)

        runtime.register("MyStrategy", definition=_definition(), symbol=None)

        assert events == []

    def test_a_raising_callback_does_not_break_registration(self):
        runtime, manager = _runtime()

        def _raises(event: RuntimeEvent) -> None:
            raise RuntimeError("boom")

        runtime.on_event(_raises)

        ok = runtime.register("MyStrategy", definition=_definition(), symbol="NIFTY")  # must not raise

        assert ok is True
        assert "MyStrategy" in manager.list_strategies()


class TestCandleWiringEndToEnd:
    def test_a_real_candle_stream_reaches_signal_engine(self):
        """True end-to-end: real CandleBuilder, real ticks, real BuilderStrategyEvaluator, real SignalEngine."""
        manager = StrategyManager()
        signal_engine = SignalEngine()
        candle_builder = CandleBuilder(timeframes=[Timeframe.ONE_MINUTE])
        runtime = LiveStrategyRuntime(manager, IndicatorService(), signal_engine, candle_builder, timeframe=Timeframe.ONE_MINUTE)
        runtime.register("MyStrategy", definition=_VWAP_ABOVE_DEFINITION, symbol="NIFTY")

        received: list[StrategyResult] = []
        signal_engine.on_signal(received.append)

        base = datetime(2026, 1, 1, 9, 15, tzinfo=UTC)
        # tick1 opens bucket0 (price 90); tick2 (one minute later) completes bucket0's
        # candle (flat O=H=L=C=90, vol=1000) and opens bucket1; tick3 completes bucket1's
        # candle (flat 118, vol=1000) — same VWAP-crossing math verified in
        # test_builder_strategy_evaluator.py: vwap after both candles ~104.67, close 118 > vwap.
        candle_builder.process_tick(Tick(symbol="NIFTY", exchange="NSE_EQ", price=90, volume=1000, timestamp=base))
        candle_builder.process_tick(Tick(symbol="NIFTY", exchange="NSE_EQ", price=118, volume=1000, timestamp=base + timedelta(minutes=1)))
        candle_builder.process_tick(Tick(symbol="NIFTY", exchange="NSE_EQ", price=118, volume=1000, timestamp=base + timedelta(minutes=2)))

        assert len(received) == 1
        assert received[0].strategy_name == "MyStrategy"
        assert received[0].signal.signal_type == SignalType.BUY_CALL

        health = runtime.find("MyStrategy")
        assert health.signals_today == 1
        assert health.last_signal == SignalType.BUY_CALL
        assert health.last_candle_at is not None
        assert health.evaluation_time_ms is not None

    def test_a_second_candlebuilder_timeframe_is_ignored(self):
        manager = StrategyManager()
        signal_engine = SignalEngine()
        candle_builder = CandleBuilder(timeframes=[Timeframe.ONE_MINUTE, Timeframe.FIVE_MINUTE])
        runtime = LiveStrategyRuntime(manager, IndicatorService(), signal_engine, candle_builder, timeframe=Timeframe.ONE_MINUTE)
        runtime.register("MyStrategy", definition=_VWAP_ABOVE_DEFINITION, symbol="NIFTY")

        # A candle completing on the 5-minute bucket must not reach a strategy registered for 1-minute.
        runtime._on_candle_complete("NIFTY", Timeframe.FIVE_MINUTE, _candle(0, close=118))  # noqa: SLF001

        assert runtime.find("MyStrategy").last_candle_at is None

    def test_only_the_matching_symbol_is_routed(self):
        manager = StrategyManager()
        signal_engine = SignalEngine()
        candle_builder = CandleBuilder(timeframes=[Timeframe.ONE_MINUTE])
        runtime = LiveStrategyRuntime(manager, IndicatorService(), signal_engine, candle_builder, timeframe=Timeframe.ONE_MINUTE)
        runtime.register("MyStrategy", definition=_VWAP_ABOVE_DEFINITION, symbol="NIFTY")

        runtime._on_candle_complete("BANKNIFTY", Timeframe.ONE_MINUTE, _candle(0, close=118))  # noqa: SLF001

        assert runtime.find("MyStrategy").last_candle_at is None

    def test_paused_strategy_does_not_receive_candles(self):
        manager = StrategyManager()
        signal_engine = SignalEngine()
        candle_builder = CandleBuilder(timeframes=[Timeframe.ONE_MINUTE])
        runtime = LiveStrategyRuntime(manager, IndicatorService(), signal_engine, candle_builder, timeframe=Timeframe.ONE_MINUTE)
        runtime.register("MyStrategy", definition=_VWAP_ABOVE_DEFINITION, symbol="NIFTY")
        runtime.pause("MyStrategy")

        runtime._on_candle_complete("NIFTY", Timeframe.ONE_MINUTE, _candle(0, close=118))  # noqa: SLF001

        assert runtime.find("MyStrategy").last_candle_at is None


class TestFaultIsolation:
    def test_one_broken_strategy_does_not_stop_another(self):
        manager = StrategyManager()
        signal_engine = SignalEngine()
        candle_builder = CandleBuilder(timeframes=[Timeframe.ONE_MINUTE])
        runtime = LiveStrategyRuntime(manager, IndicatorService(), signal_engine, candle_builder, timeframe=Timeframe.ONE_MINUTE)
        runtime.register("Healthy", definition=_VWAP_ABOVE_DEFINITION, symbol="NIFTY")
        runtime.register("Broken", definition=_VWAP_ABOVE_DEFINITION, symbol="NIFTY")

        broken_reg = runtime._registrations["Broken"]  # noqa: SLF001

        def _raises(candle: Candle):
            raise RuntimeError("evaluator blew up")

        broken_reg.evaluator.on_new_candle = _raises

        events: list[RuntimeEvent] = []
        runtime.on_event(events.append)

        runtime._on_candle_complete("NIFTY", Timeframe.ONE_MINUTE, _candle(0, close=118))  # noqa: SLF001

        healthy_health = runtime.find("Healthy")
        broken_health = runtime.find("Broken")

        assert healthy_health.last_candle_at is not None  # unaffected by the other strategy's failure
        assert healthy_health.error_count == 0
        assert broken_health.error_count == 1
        assert broken_health.health == StrategyHealth.ERROR
        assert broken_health.state == RuntimeState.ACTIVE  # an error pauses nothing — it's tried again next candle

        error_events = [e for e in events if e.event_type == RuntimeEventType.STRATEGY_ERROR]
        assert len(error_events) == 1
        assert error_events[0].payload["strategy_name"] == "Broken"

    def test_a_broken_strategy_is_retried_on_the_next_candle(self):
        manager = StrategyManager()
        signal_engine = SignalEngine()
        candle_builder = CandleBuilder(timeframes=[Timeframe.ONE_MINUTE])
        runtime = LiveStrategyRuntime(manager, IndicatorService(), signal_engine, candle_builder, timeframe=Timeframe.ONE_MINUTE)
        runtime.register("MyStrategy", definition=_VWAP_ABOVE_DEFINITION, symbol="NIFTY")

        runtime._on_candle_complete("NIFTY", Timeframe.ONE_MINUTE, _candle(0, close=90))  # noqa: SLF001
        runtime._on_candle_complete("NIFTY", Timeframe.ONE_MINUTE, _candle(1, close=118))  # noqa: SLF001

        health = runtime.find("MyStrategy")
        assert health.error_count == 0
        assert health.last_candle_at is not None
