"""
tests/unit/test_builder_strategy_evaluator.py

Covers BuilderStrategyEvaluator end-to-end: candles in, a real Signal
out, using the real IndicatorService (pure math, no I/O — safe to use
directly rather than mocking). Feeds synthetic Candle sequences directly
via on_new_candle(), same style as DemoStrategy's own coverage in
test_strategy_registry_service.py's _AlwaysHold usage.
"""

from datetime import UTC, datetime, timedelta

from src.domain.entities.candle import Candle
from src.domain.entities.interval import CandleInterval
from src.domain.entities.signal import SignalType
from src.services.indicator_service import IndicatorService
from src.services.strategies.builder_strategy_evaluator import BuilderStrategyEvaluator

_T0 = datetime(2026, 1, 1, 9, 15, tzinfo=UTC)


def _candle(i: int, *, high: float, low: float, close: float, volume: float = 1000.0) -> Candle:
    return Candle(timestamp=_T0 + timedelta(minutes=i), open=close, high=high, low=low, close=close, volume=volume)


def _evaluator(definition: dict, *, name: str = "Test") -> BuilderStrategyEvaluator:
    return BuilderStrategyEvaluator(
        name=name,
        definition=definition,
        symbol="NIFTY",
        timeframe=CandleInterval.ONE_MINUTE,
        indicator_service=IndicatorService(),
    )


_VWAP_ABOVE_ENTRY = {
    "entry_rules": {"operator": "AND", "blocks": [{"id": "e1", "type": "VWAP", "params": {"direction": "ABOVE"}}]},
    "confirmation_rules": {"operator": "AND", "blocks": []},
}


class TestName:
    def test_returns_the_provided_name(self):
        evaluator = _evaluator(_VWAP_ABOVE_ENTRY, name="MyBuilderStrategy")
        assert evaluator.name == "MyBuilderStrategy"


class TestWarmUp:
    def test_insufficient_history_holds_without_raising(self):
        definition = {
            "entry_rules": {"operator": "AND", "blocks": [{"id": "e1", "type": "RSI", "params": {"period": 14, "threshold": 30}}]},
            "confirmation_rules": {"operator": "AND", "blocks": []},
        }
        evaluator = _evaluator(definition)
        evaluator.initialize()

        signal = evaluator.on_new_candle(_candle(0, high=101, low=99, close=100))

        assert signal.signal_type == SignalType.HOLD
        assert "Warming up" in signal.reason[0]


class TestEntrySignal:
    def test_bullish_vwap_entry_with_no_confirmation_produces_buy_call(self):
        evaluator = _evaluator(_VWAP_ABOVE_ENTRY)
        evaluator.initialize()

        evaluator.on_new_candle(_candle(0, high=100, low=90, close=90))
        # typical_price #1 = 93.33, vwap = 93.33. typical_price #2 = 116, cumulative vwap = 104.67.
        signal = evaluator.on_new_candle(_candle(1, high=120, low=110, close=118))

        assert signal.signal_type == SignalType.BUY_CALL
        assert signal.symbol == "NIFTY"
        assert signal.reason  # explains which condition(s) drove it

    def test_unsupported_entry_type_holds_without_raising(self):
        definition = {
            "entry_rules": {"operator": "AND", "blocks": [{"id": "e1", "type": "SUPERTREND", "params": {}}]},
            "confirmation_rules": {"operator": "AND", "blocks": []},
        }
        evaluator = _evaluator(definition)
        evaluator.initialize()

        signal = evaluator.on_new_candle(_candle(0, high=101, low=99, close=100))

        assert signal.signal_type == SignalType.HOLD


class TestConfirmationRules:
    def test_disagreeing_confirmation_suppresses_the_entry_signal(self):
        definition = {
            "entry_rules": _VWAP_ABOVE_ENTRY["entry_rules"],
            "confirmation_rules": {"operator": "AND", "blocks": [{"id": "c1", "type": "VWAP", "params": {"direction": "BELOW"}}]},
        }
        evaluator = _evaluator(definition)
        evaluator.initialize()

        evaluator.on_new_candle(_candle(0, high=100, low=90, close=90))
        signal = evaluator.on_new_candle(_candle(1, high=120, low=110, close=118))

        # Entry (VWAP ABOVE) would pass bullish, but confirmation (VWAP BELOW) can't
        # also pass on the same candle — they disagree, so the signal is suppressed.
        assert signal.signal_type == SignalType.HOLD

    def test_empty_confirmation_blocks_is_trivially_satisfied(self):
        evaluator = _evaluator(_VWAP_ABOVE_ENTRY)
        evaluator.initialize()

        evaluator.on_new_candle(_candle(0, high=100, low=90, close=90))
        signal = evaluator.on_new_candle(_candle(1, high=120, low=110, close=118))

        assert signal.signal_type == SignalType.BUY_CALL


class TestResetAndInitialize:
    def test_reset_clears_candle_history(self):
        definition = {
            "entry_rules": {"operator": "AND", "blocks": [{"id": "e1", "type": "RSI", "params": {"period": 3, "threshold": 30}}]},
            "confirmation_rules": {"operator": "AND", "blocks": []},
        }
        evaluator = _evaluator(definition)
        evaluator.initialize()
        for i in range(5):
            evaluator.on_new_candle(_candle(i, high=101, low=99, close=100 + i))

        evaluator.reset()
        # Right after reset, history is empty again — one candle isn't enough for RSI(3) (needs 4).
        signal = evaluator.on_new_candle(_candle(0, high=101, low=99, close=100))
        assert signal.signal_type == SignalType.HOLD
        assert "Warming up" in signal.reason[0]
