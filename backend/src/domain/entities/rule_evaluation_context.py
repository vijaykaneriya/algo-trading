"""
domain/entities/rule_evaluation_context.py

Bundles everything the Strategy Builder's rule interpreter
(services/builder_rule_evaluator.py) needs to evaluate one section
(Entry or Confirmation) of a `builder_definition` against real market
data, at one point in time.

Why full indicator series instead of SignalContext's fixed current+
previous snapshot?
  SignalContext (signal_context.py) intentionally carries only "current +
  previous" for each of its 4 fixed indicators, precisely so evaluators
  never have to re-derive "how far back to look." A builder-composed rule
  set can't use that shape: which indicators are needed, and at what
  periods, is only known once a specific `builder_definition` is parsed —
  two blocks in the same definition can legitimately want different
  periods of the same indicator type. So this context carries each
  indicator's full computed series instead. Every IndicatorService
  calculator's output is guaranteed aligned so the series' last element
  always corresponds to `candles[-1]` and the second-last to
  `candles[-2]` (confirmed directly against services/indicators/{ema,rsi,
  macd,vwap}.py) — so "current vs previous" is still just a single,
  uniform `series[-1]`/`series[-2]` lookup per block evaluator, not a
  re-derivation of alignment logic.
"""

from dataclasses import dataclass

from src.domain.entities.candle import Candle
from src.domain.entities.indicator import IndicatorPoint, MACDPoint
from src.domain.entities.interval import CandleInterval


@dataclass(frozen=True, slots=True)
class RuleEvaluationContext:
    """Snapshot of closed candles plus every pre-computed indicator series a definition's blocks reference."""

    symbol: str
    timeframe: CandleInterval
    candles: list[Candle]
    indicators: dict[str, list[IndicatorPoint]]
    macd: dict[str, list[MACDPoint]]
