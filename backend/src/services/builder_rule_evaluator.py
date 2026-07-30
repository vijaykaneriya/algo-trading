"""
services/builder_rule_evaluator.py

The Strategy Builder's rule interpreter — evaluates one Entry or
Confirmation section of a `builder_definition` (a dict shaped by
api/v1/schemas/strategy_builder.py's RuleSectionSchema) against a
RuleEvaluationContext and returns whether it passed, and if so, which
direction it implies.

Deliberately pure: no I/O, no IndicatorService import. Every per-type
`_evaluate_*` function reads only pre-computed series off
`ctx.indicators`/`ctx.macd` — the caller (BuilderStrategyEvaluator) is
responsible for knowing which series a given definition's blocks need and
computing them once per candle, same "compute once, evaluators stay
simple pure functions" division of labor SignalEngine already uses for
SignalContext/EmaRsiVwapEvaluator.

v1 supports 6 Entry types (EMA_CROSS, RSI, MACD, VWAP, PRICE_BREAKOUT,
VOLUME_BREAKOUT) and 1 Confirmation type (VOLUME_CONFIRMATION) — the
scope locked in for this step. Every other type in the frontend's rule
catalog (SUPERTREND, DONCHIAN, ATR, CUSTOM, TREND_CONFIRMATION,
HIGHER_TIMEFRAME_CONFIRMATION, MARKET_BREADTH, VOLATILITY_FILTER,
CUSTOM_CONFIRMATION) is recognized but returns an explicit "not
supported" BlockResult — never silently ignored, never treated as a
pass.

Direction conventions below are *inferred*, not specified anywhere in the
rule catalog schema — call this out as revisitable, not a fixed contract.
Nothing in this module can place a real trade on its own (see
BuilderStrategyEvaluator's own docstring), so a wrong inference here is
low-risk to correct later, not a live-money hazard today.
"""

from collections.abc import Callable

from src.domain.entities.rule_evaluation_context import RuleEvaluationContext
from src.domain.entities.rule_evaluation_result import BlockResult, SectionResult

_UNSUPPORTED_REASON = "{type} not supported by the interpreter (v1)"


def evaluate_block(block: dict, ctx: RuleEvaluationContext) -> BlockResult:
    block_id = block.get("id", "")
    block_type = block.get("type", "")
    params = block.get("params") or {}

    handler = _BLOCK_EVALUATORS.get(block_type)
    if handler is None:
        return BlockResult(
            block_id=block_id,
            block_type=block_type,
            passed=False,
            bias=None,
            reason=_UNSUPPORTED_REASON.format(type=block_type),
        )
    return handler(block_id, block_type, params, ctx)


def evaluate_section(section: dict, ctx: RuleEvaluationContext) -> SectionResult:
    """
    Applies `section["operator"]` (AND/OR, default AND) across every
    *enabled* block. AND requires every block to pass; OR requires at
    least one. Either way, the passing blocks' non-NEUTRAL biases must
    all agree — a disagreement (or no directional block passing at all)
    means no signal, not a guess.
    """
    section = section or {}
    operator = section.get("operator", "AND")
    blocks = section.get("blocks", [])
    enabled_blocks = [b for b in blocks if b.get("enabled", True)]

    if not enabled_blocks:
        return SectionResult(passed=False, bias=None, block_results=[])

    results = [evaluate_block(b, ctx) for b in enabled_blocks]
    passing = [r for r in results if r.passed]

    if operator == "AND":
        candidates = passing if len(passing) == len(results) else []
    else:
        candidates = passing

    if not candidates:
        return SectionResult(passed=False, bias=None, block_results=results)

    directional = {r.bias for r in candidates if r.bias not in (None, "NEUTRAL")}
    if len(directional) != 1:
        return SectionResult(passed=False, bias=None, block_results=results)

    return SectionResult(passed=True, bias=next(iter(directional)), block_results=results)


def _evaluate_ema_cross(block_id: str, block_type: str, params: dict, ctx: RuleEvaluationContext) -> BlockResult:
    fast_period = int(params.get("fastPeriod", 9))
    slow_period = int(params.get("slowPeriod", 21))
    fast = ctx.indicators.get(f"EMA_{fast_period}")
    slow = ctx.indicators.get(f"EMA_{slow_period}")
    if not fast or not slow or len(fast) < 2 or len(slow) < 2:
        return BlockResult(block_id, block_type, False, None, "Insufficient candle history for EMA cross")

    crossed_above = fast[-2].value <= slow[-2].value and fast[-1].value > slow[-1].value
    crossed_below = fast[-2].value >= slow[-2].value and fast[-1].value < slow[-1].value
    if crossed_above:
        return BlockResult(block_id, block_type, True, "BULLISH", "EMA fast crossed above slow")
    if crossed_below:
        return BlockResult(block_id, block_type, True, "BEARISH", "EMA fast crossed below slow")
    return BlockResult(block_id, block_type, False, None, "No EMA crossover")


def _evaluate_rsi(block_id: str, block_type: str, params: dict, ctx: RuleEvaluationContext) -> BlockResult:
    period = int(params.get("period", 14))
    threshold = float(params.get("threshold", 30))
    series = ctx.indicators.get(f"RSI_{period}")
    if not series or len(series) < 2:
        return BlockResult(block_id, block_type, False, None, "Insufficient candle history for RSI")

    # Convention (inferred — see module docstring): a single RSI block only
    # ever expresses a bullish crossing-up-through-threshold signal. An
    # author wanting a bearish RSI condition needs a second block/threshold
    # — the catalog gives one threshold, not a direction, per block.
    crossed_up = series[-2].value <= threshold and series[-1].value > threshold
    if crossed_up:
        return BlockResult(block_id, block_type, True, "BULLISH", f"RSI crossed above {threshold:g}")
    return BlockResult(block_id, block_type, False, None, f"RSI did not cross above {threshold:g} (currently {series[-1].value:.2f})")


def _evaluate_macd(block_id: str, block_type: str, params: dict, ctx: RuleEvaluationContext) -> BlockResult:
    fast_period = int(params.get("fastPeriod", 12))
    slow_period = int(params.get("slowPeriod", 26))
    signal_period = int(params.get("signalPeriod", 9))
    series = ctx.macd.get(f"MACD_{fast_period}_{slow_period}_{signal_period}")
    if not series or len(series) < 2:
        return BlockResult(block_id, block_type, False, None, "Insufficient candle history for MACD")

    crossed_above = series[-2].macd <= series[-2].signal and series[-1].macd > series[-1].signal
    crossed_below = series[-2].macd >= series[-2].signal and series[-1].macd < series[-1].signal
    if crossed_above:
        return BlockResult(block_id, block_type, True, "BULLISH", "MACD crossed above signal line")
    if crossed_below:
        return BlockResult(block_id, block_type, True, "BEARISH", "MACD crossed below signal line")
    return BlockResult(block_id, block_type, False, None, "No MACD crossover")


def _evaluate_vwap(block_id: str, block_type: str, params: dict, ctx: RuleEvaluationContext) -> BlockResult:
    direction = params.get("direction", "ABOVE")
    series = ctx.indicators.get("VWAP")
    if not series:
        return BlockResult(block_id, block_type, False, None, "Insufficient candle history for VWAP")

    close = ctx.candles[-1].close
    vwap_value = series[-1].value
    if direction == "ABOVE":
        passed, bias = close > vwap_value, "BULLISH"
    elif direction == "BELOW":
        passed, bias = close < vwap_value, "BEARISH"
    else:
        return BlockResult(block_id, block_type, False, None, f"Unknown VWAP direction '{direction}'")

    if passed:
        return BlockResult(block_id, block_type, True, bias, f"Price {direction.lower()} VWAP")
    return BlockResult(block_id, block_type, False, None, f"Price not {direction.lower()} VWAP")


def _evaluate_price_breakout(block_id: str, block_type: str, params: dict, ctx: RuleEvaluationContext) -> BlockResult:
    lookback = int(params.get("lookbackPeriod", 20))
    direction = params.get("direction", "ABOVE")
    if len(ctx.candles) < lookback + 1:
        return BlockResult(block_id, block_type, False, None, "Insufficient candle history for price breakout")

    window = ctx.candles[-(lookback + 1) : -1]  # the lookback window, excluding the current candle
    close = ctx.candles[-1].close
    if direction == "ABOVE":
        reference, bias = max(c.high for c in window), "BULLISH"
        passed = close > reference
    elif direction == "BELOW":
        reference, bias = min(c.low for c in window), "BEARISH"
        passed = close < reference
    else:
        return BlockResult(block_id, block_type, False, None, f"Unknown breakout direction '{direction}'")

    if passed:
        return BlockResult(block_id, block_type, True, bias, f"Price broke {direction.lower()} the {lookback}-bar range")
    return BlockResult(block_id, block_type, False, None, f"Price has not broken {direction.lower()} the {lookback}-bar range")


def _evaluate_volume_breakout(block_id: str, block_type: str, params: dict, ctx: RuleEvaluationContext) -> BlockResult:
    lookback = int(params.get("lookbackPeriod", 20))
    multiplier = float(params.get("multiplier", 2))
    if len(ctx.candles) < lookback + 1:
        return BlockResult(block_id, block_type, False, None, "Insufficient candle history for volume breakout")

    window = ctx.candles[-(lookback + 1) : -1]
    avg_volume = sum(c.volume for c in window) / len(window)
    current_volume = ctx.candles[-1].volume
    if avg_volume <= 0:
        return BlockResult(block_id, block_type, False, None, "No average volume to compare against")

    if current_volume > multiplier * avg_volume:
        # Direction-neutral by design — see module/entity docstrings.
        return BlockResult(block_id, block_type, True, "NEUTRAL", f"Volume exceeded {multiplier:g}x its {lookback}-bar average")
    return BlockResult(block_id, block_type, False, None, "Volume did not exceed its recent average")


def _evaluate_volume_confirmation(block_id: str, block_type: str, params: dict, ctx: RuleEvaluationContext) -> BlockResult:
    min_volume = float(params.get("minVolume", 100000))
    current_volume = ctx.candles[-1].volume
    if current_volume >= min_volume:
        return BlockResult(block_id, block_type, True, "NEUTRAL", f"Volume >= {min_volume:g}")
    return BlockResult(block_id, block_type, False, None, f"Volume below minimum ({current_volume:g} < {min_volume:g})")


_BLOCK_EVALUATORS: dict[str, Callable[[str, str, dict, RuleEvaluationContext], BlockResult]] = {
    "EMA_CROSS": _evaluate_ema_cross,
    "RSI": _evaluate_rsi,
    "MACD": _evaluate_macd,
    "VWAP": _evaluate_vwap,
    "PRICE_BREAKOUT": _evaluate_price_breakout,
    "VOLUME_BREAKOUT": _evaluate_volume_breakout,
    "VOLUME_CONFIRMATION": _evaluate_volume_confirmation,
}
