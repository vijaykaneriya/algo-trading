"""
tests/unit/test_builder_rule_evaluator.py

Covers services/builder_rule_evaluator.py — every supported block type's
bullish/bearish/neutral/fail cases, unsupported-type handling, and the
AND/OR section-combinator logic (including bias conflicts and disabled
blocks).
"""

from datetime import UTC, datetime

from src.domain.entities.candle import Candle
from src.domain.entities.indicator import IndicatorPoint, MACDPoint
from src.domain.entities.interval import CandleInterval
from src.domain.entities.rule_evaluation_context import RuleEvaluationContext
from src.services.builder_rule_evaluator import evaluate_block, evaluate_section

_T0 = datetime(2026, 1, 1, tzinfo=UTC)


def _candle(i: int, *, high: float = 10.0, low: float = 9.0, close: float = 9.5, volume: float = 100.0) -> Candle:
    return Candle(timestamp=_T0.replace(minute=i), open=close, high=high, low=low, close=close, volume=volume)


def _point(i: int, value: float) -> IndicatorPoint:
    return IndicatorPoint(timestamp=_T0.replace(minute=i), value=value)


def _macd_point(i: int, macd: float, signal: float) -> MACDPoint:
    return MACDPoint(timestamp=_T0.replace(minute=i), macd=macd, signal=signal, histogram=macd - signal)


def _ctx(**kwargs) -> RuleEvaluationContext:
    defaults = dict(symbol="NIFTY", timeframe=CandleInterval.ONE_MINUTE, candles=[], indicators={}, macd={})
    defaults.update(kwargs)
    return RuleEvaluationContext(**defaults)


class TestEmaCross:
    def test_bullish_crossover(self):
        ctx = _ctx(indicators={"EMA_9": [_point(0, 10), _point(1, 12)], "EMA_21": [_point(0, 11), _point(1, 11)]})
        result = evaluate_block({"id": "b1", "type": "EMA_CROSS", "params": {"fastPeriod": 9, "slowPeriod": 21}}, ctx)
        assert result.passed is True
        assert result.bias == "BULLISH"

    def test_bearish_crossover(self):
        ctx = _ctx(indicators={"EMA_9": [_point(0, 12), _point(1, 10)], "EMA_21": [_point(0, 11), _point(1, 11)]})
        result = evaluate_block({"id": "b1", "type": "EMA_CROSS", "params": {"fastPeriod": 9, "slowPeriod": 21}}, ctx)
        assert result.passed is True
        assert result.bias == "BEARISH"

    def test_no_crossover_fails(self):
        ctx = _ctx(indicators={"EMA_9": [_point(0, 12), _point(1, 13)], "EMA_21": [_point(0, 10), _point(1, 10)]})
        result = evaluate_block({"id": "b1", "type": "EMA_CROSS", "params": {"fastPeriod": 9, "slowPeriod": 21}}, ctx)
        assert result.passed is False
        assert result.bias is None

    def test_insufficient_history_fails_gracefully(self):
        ctx = _ctx(indicators={"EMA_9": [_point(0, 10)], "EMA_21": [_point(0, 11)]})
        result = evaluate_block({"id": "b1", "type": "EMA_CROSS", "params": {"fastPeriod": 9, "slowPeriod": 21}}, ctx)
        assert result.passed is False


class TestRsi:
    def test_crossing_above_threshold_is_bullish(self):
        ctx = _ctx(indicators={"RSI_14": [_point(0, 28), _point(1, 32)]})
        result = evaluate_block({"id": "b1", "type": "RSI", "params": {"period": 14, "threshold": 30}}, ctx)
        assert result.passed is True
        assert result.bias == "BULLISH"

    def test_not_crossing_fails(self):
        ctx = _ctx(indicators={"RSI_14": [_point(0, 35), _point(1, 40)]})
        result = evaluate_block({"id": "b1", "type": "RSI", "params": {"period": 14, "threshold": 30}}, ctx)
        assert result.passed is False
        assert result.bias is None


class TestMacd:
    def test_bullish_crossover(self):
        ctx = _ctx(macd={"MACD_12_26_9": [_macd_point(0, -1, 0), _macd_point(1, 1, 0)]})
        result = evaluate_block({"id": "b1", "type": "MACD", "params": {}}, ctx)
        assert result.passed is True
        assert result.bias == "BULLISH"

    def test_bearish_crossover(self):
        ctx = _ctx(macd={"MACD_12_26_9": [_macd_point(0, 1, 0), _macd_point(1, -1, 0)]})
        result = evaluate_block({"id": "b1", "type": "MACD", "params": {}}, ctx)
        assert result.passed is True
        assert result.bias == "BEARISH"

    def test_no_crossover_fails(self):
        ctx = _ctx(macd={"MACD_12_26_9": [_macd_point(0, 1, 0), _macd_point(1, 2, 0)]})
        result = evaluate_block({"id": "b1", "type": "MACD", "params": {}}, ctx)
        assert result.passed is False


class TestVwap:
    def test_above_direction_bullish(self):
        ctx = _ctx(candles=[_candle(0, close=105)], indicators={"VWAP": [_point(0, 100)]})
        result = evaluate_block({"id": "b1", "type": "VWAP", "params": {"direction": "ABOVE"}}, ctx)
        assert result.passed is True
        assert result.bias == "BULLISH"

    def test_below_direction_bearish(self):
        ctx = _ctx(candles=[_candle(0, close=95)], indicators={"VWAP": [_point(0, 100)]})
        result = evaluate_block({"id": "b1", "type": "VWAP", "params": {"direction": "BELOW"}}, ctx)
        assert result.passed is True
        assert result.bias == "BEARISH"

    def test_wrong_side_fails(self):
        ctx = _ctx(candles=[_candle(0, close=95)], indicators={"VWAP": [_point(0, 100)]})
        result = evaluate_block({"id": "b1", "type": "VWAP", "params": {"direction": "ABOVE"}}, ctx)
        assert result.passed is False


class TestPriceBreakout:
    def test_breaks_above_range_is_bullish(self):
        candles = [_candle(0, high=10), _candle(1, high=10), _candle(2, high=10), _candle(3, close=15)]
        ctx = _ctx(candles=candles)
        result = evaluate_block({"id": "b1", "type": "PRICE_BREAKOUT", "params": {"lookbackPeriod": 3, "direction": "ABOVE"}}, ctx)
        assert result.passed is True
        assert result.bias == "BULLISH"

    def test_within_range_fails(self):
        candles = [_candle(0, high=10), _candle(1, high=10), _candle(2, high=10), _candle(3, close=5)]
        ctx = _ctx(candles=candles)
        result = evaluate_block({"id": "b1", "type": "PRICE_BREAKOUT", "params": {"lookbackPeriod": 3, "direction": "ABOVE"}}, ctx)
        assert result.passed is False

    def test_insufficient_history_fails_gracefully(self):
        ctx = _ctx(candles=[_candle(0)])
        result = evaluate_block({"id": "b1", "type": "PRICE_BREAKOUT", "params": {"lookbackPeriod": 20}}, ctx)
        assert result.passed is False


class TestVolumeBreakout:
    def test_volume_spike_is_neutral_pass(self):
        candles = [_candle(0, volume=100), _candle(1, volume=100), _candle(2, volume=100), _candle(3, volume=250)]
        ctx = _ctx(candles=candles)
        result = evaluate_block({"id": "b1", "type": "VOLUME_BREAKOUT", "params": {"lookbackPeriod": 3, "multiplier": 2}}, ctx)
        assert result.passed is True
        assert result.bias == "NEUTRAL"

    def test_normal_volume_fails(self):
        candles = [_candle(0, volume=100), _candle(1, volume=100), _candle(2, volume=100), _candle(3, volume=110)]
        ctx = _ctx(candles=candles)
        result = evaluate_block({"id": "b1", "type": "VOLUME_BREAKOUT", "params": {"lookbackPeriod": 3, "multiplier": 2}}, ctx)
        assert result.passed is False


class TestVolumeConfirmation:
    def test_above_minimum_passes(self):
        ctx = _ctx(candles=[_candle(0, volume=600)])
        result = evaluate_block({"id": "b1", "type": "VOLUME_CONFIRMATION", "params": {"minVolume": 500}}, ctx)
        assert result.passed is True
        assert result.bias == "NEUTRAL"

    def test_below_minimum_fails(self):
        ctx = _ctx(candles=[_candle(0, volume=400)])
        result = evaluate_block({"id": "b1", "type": "VOLUME_CONFIRMATION", "params": {"minVolume": 500}}, ctx)
        assert result.passed is False


class TestUnsupportedType:
    def test_returns_explicit_not_supported(self):
        ctx = _ctx()
        result = evaluate_block({"id": "b1", "type": "SUPERTREND", "params": {}}, ctx)
        assert result.passed is False
        assert result.bias is None
        assert "not supported" in result.reason


class TestEvaluateSection:
    def test_empty_section_fails(self):
        result = evaluate_section({"operator": "AND", "blocks": []}, _ctx())
        assert result.passed is False
        assert result.bias is None

    def test_and_requires_all_blocks_and_agreement(self):
        section = {
            "operator": "AND",
            "blocks": [
                {"id": "b1", "type": "VWAP", "params": {"direction": "ABOVE"}},
                {"id": "b2", "type": "VOLUME_CONFIRMATION", "params": {"minVolume": 100}},
            ],
        }
        ctx = _ctx(candles=[_candle(0, close=105, volume=200)], indicators={"VWAP": [_point(0, 100)]})
        result = evaluate_section(section, ctx)
        assert result.passed is True
        assert result.bias == "BULLISH"  # VWAP's BULLISH wins; VOLUME_CONFIRMATION's NEUTRAL doesn't conflict

    def test_and_with_conflicting_bias_fails(self):
        section = {
            "operator": "AND",
            "blocks": [
                {"id": "b1", "type": "EMA_CROSS", "params": {"fastPeriod": 9, "slowPeriod": 21}},
                {"id": "b2", "type": "VWAP", "params": {"direction": "BELOW"}},
            ],
        }
        ctx = _ctx(
            candles=[_candle(0, close=95)],
            indicators={
                "EMA_9": [_point(0, 10), _point(1, 12)],
                "EMA_21": [_point(0, 11), _point(1, 11)],
                "VWAP": [_point(0, 100)],
            },
        )
        result = evaluate_section(section, ctx)
        assert result.passed is False  # EMA says BULLISH, VWAP says BEARISH — conflict

    def test_or_passes_on_one_match(self):
        section = {
            "operator": "OR",
            "blocks": [
                {"id": "b1", "type": "RSI", "params": {"period": 14, "threshold": 30}},
                {"id": "b2", "type": "VWAP", "params": {"direction": "ABOVE"}},
            ],
        }
        ctx = _ctx(
            candles=[_candle(0, close=105)],
            indicators={"RSI_14": [_point(0, 35), _point(1, 40)], "VWAP": [_point(0, 100)]},
        )
        result = evaluate_section(section, ctx)
        assert result.passed is True
        assert result.bias == "BULLISH"

    def test_disabled_block_is_skipped(self):
        section = {
            "operator": "AND",
            "blocks": [
                {"id": "b1", "type": "VWAP", "params": {"direction": "ABOVE"}, "enabled": True},
                {"id": "b2", "type": "RSI", "params": {"period": 14, "threshold": 30}, "enabled": False},
            ],
        }
        ctx = _ctx(candles=[_candle(0, close=105)], indicators={"VWAP": [_point(0, 100)]})
        result = evaluate_section(section, ctx)
        assert result.passed is True
        assert len(result.block_results) == 1

    def test_all_neutral_blocks_never_pass(self):
        section = {
            "operator": "AND",
            "blocks": [{"id": "b1", "type": "VOLUME_CONFIRMATION", "params": {"minVolume": 100}}],
        }
        ctx = _ctx(candles=[_candle(0, volume=200)])
        result = evaluate_section(section, ctx)
        assert result.passed is False  # passes individually, but no directional block to trade on
