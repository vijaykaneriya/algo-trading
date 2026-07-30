"""
domain/entities/signal_context.py

Bundles everything a SignalEvaluator needs to decide BUY_CALL / BUY_PUT /
HOLD for one symbol/timeframe, at one point in time.

Why "current + previous" instead of full indicator series?
  A crossover (EMA9 vs EMA21) and a volume comparison are inherently
  two-point questions — a single snapshot can't tell you a crossover just
  happened, only that fast > slow *right now*. Carrying the full series
  into the evaluator would force every future SignalEvaluator to
  re-derive "previous" itself and re-litigate how far back to look.
  SignalEngine (which already has the full series to compute this from)
  does that alignment once, here, so evaluators stay simple, pure
  functions of a fixed-shape snapshot.
"""

from dataclasses import dataclass

from src.domain.entities.candle import Candle
from src.domain.entities.interval import CandleInterval


@dataclass(frozen=True, slots=True)
class SignalContext:
    """Snapshot of the latest closed candle and indicator values, plus the previous candle's."""

    symbol: str
    timeframe: CandleInterval
    candle: Candle
    previous_candle: Candle
    ema_fast: float
    ema_fast_previous: float
    ema_slow: float
    ema_slow_previous: float
    rsi: float
    vwap: float
