"""
tests/unit/test_signal_engine.py

New baseline test file for SignalEngine — scoped to publish_result(),
the one new method this step adds (not a backfill of evaluate()'s
existing, already-implicitly-covered behavior).
"""

from datetime import UTC, datetime

from src.domain.entities.interval import CandleInterval
from src.domain.entities.signal import Signal, SignalType, StrategyResult
from src.services.signal_engine import SignalEngine


def _result(strategy_name: str = "MyBuilderStrategy") -> StrategyResult:
    signal = Signal(
        signal_type=SignalType.BUY_CALL,
        symbol="NIFTY",
        timeframe=CandleInterval.FIVE_MINUTE,
        timestamp=datetime(2026, 1, 1, tzinfo=UTC),
        reason=["EMA crossed above"],
    )
    return StrategyResult(strategy_name=strategy_name, signal=signal)


class TestPublishResult:
    def test_reaches_on_signal_subscribers(self):
        engine = SignalEngine()
        received: list[StrategyResult] = []
        engine.on_signal(received.append)

        engine.publish_result(_result())

        assert len(received) == 1
        assert received[0].strategy_name == "MyBuilderStrategy"
        assert received[0].signal.signal_type == SignalType.BUY_CALL

    def test_does_not_require_a_registered_evaluator(self):
        engine = SignalEngine()  # no evaluators registered at all
        received: list[StrategyResult] = []
        engine.on_signal(received.append)

        engine.publish_result(_result("SomeStrategyNeverRegisteredWithSignalEngine"))

        assert len(received) == 1

    def test_a_raising_subscriber_does_not_stop_others(self):
        engine = SignalEngine()
        received: list[StrategyResult] = []

        def _raises(result: StrategyResult) -> None:
            raise RuntimeError("boom")

        engine.on_signal(_raises)
        engine.on_signal(received.append)

        engine.publish_result(_result())  # must not raise

        assert len(received) == 1
