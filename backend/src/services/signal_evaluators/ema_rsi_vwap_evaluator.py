"""
services/signal_evaluators/ema_rsi_vwap_evaluator.py

EmaRsiVwapEvaluator — the initial strategy: an EMA(9/21) crossover
confirmed by RSI(14), VWAP position, and a volume increase.

BUY_CALL requires ALL of:
  - EMA9 crosses above EMA21 (was <= on the previous candle, now >)
  - RSI(14) > 55
  - candle.close > VWAP
  - candle.volume > previous candle's volume

BUY_PUT requires ALL of:
  - EMA9 crosses below EMA21 (was >= on the previous candle, now <)
  - RSI(14) < 45
  - candle.close < VWAP
  - candle.volume > previous candle's volume

Anything else -> HOLD, with a reason list explaining which condition(s)
of whichever side was closest actually failed.
"""

from src.domain.entities.signal import Signal, SignalType
from src.domain.entities.signal_context import SignalContext
from src.domain.interfaces.signal_evaluator import SignalEvaluator

_RSI_BUY_CALL_THRESHOLD = 55.0
_RSI_BUY_PUT_THRESHOLD = 45.0


class EmaRsiVwapEvaluator(SignalEvaluator):
    """EMA(9/21) crossover + RSI(14) + VWAP + volume confirmation strategy."""

    @property
    def name(self) -> str:
        return "EMA_9_21_RSI_VWAP"

    def evaluate(self, context: SignalContext) -> Signal:
        crossed_above = (
            context.ema_fast_previous <= context.ema_slow_previous
            and context.ema_fast > context.ema_slow
        )
        crossed_below = (
            context.ema_fast_previous >= context.ema_slow_previous
            and context.ema_fast < context.ema_slow
        )
        volume_confirmed = context.candle.volume > context.previous_candle.volume
        above_vwap = context.candle.close > context.vwap
        below_vwap = context.candle.close < context.vwap

        if crossed_above and context.rsi > _RSI_BUY_CALL_THRESHOLD and above_vwap and volume_confirmed:
            return self._signal(
                context,
                SignalType.BUY_CALL,
                [
                    "EMA Bullish Crossover",
                    f"RSI > {_RSI_BUY_CALL_THRESHOLD:.0f}",
                    "Price Above VWAP",
                    "Volume Confirmation",
                ],
            )

        if crossed_below and context.rsi < _RSI_BUY_PUT_THRESHOLD and below_vwap and volume_confirmed:
            return self._signal(
                context,
                SignalType.BUY_PUT,
                [
                    "EMA Bearish Crossover",
                    f"RSI < {_RSI_BUY_PUT_THRESHOLD:.0f}",
                    "Price Below VWAP",
                    "Volume Confirmation",
                ],
            )

        return self._signal(
            context,
            SignalType.HOLD,
            _hold_reasons(context, crossed_above, crossed_below, above_vwap, below_vwap, volume_confirmed),
        )

    def _signal(self, context: SignalContext, signal_type: SignalType, reason: list[str]) -> Signal:
        return Signal(
            signal_type=signal_type,
            symbol=context.symbol,
            timeframe=context.timeframe,
            timestamp=context.candle.timestamp,
            reason=reason,
        )


def _hold_reasons(
    context: SignalContext,
    crossed_above: bool,
    crossed_below: bool,
    above_vwap: bool,
    below_vwap: bool,
    volume_confirmed: bool,
) -> list[str]:
    """Explain why it's a HOLD — which of the 4 conditions on the relevant side failed."""
    if not crossed_above and not crossed_below:
        return ["No EMA crossover"]

    reasons = []
    if crossed_above:
        reasons.append("EMA Bullish Crossover")
        if not (context.rsi > _RSI_BUY_CALL_THRESHOLD):
            reasons.append(f"RSI not > {_RSI_BUY_CALL_THRESHOLD:.0f} (got {context.rsi:.2f})")
        if not above_vwap:
            reasons.append("Price not above VWAP")
        if not volume_confirmed:
            reasons.append("No volume confirmation")
    if crossed_below:
        reasons.append("EMA Bearish Crossover")
        if not (context.rsi < _RSI_BUY_PUT_THRESHOLD):
            reasons.append(f"RSI not < {_RSI_BUY_PUT_THRESHOLD:.0f} (got {context.rsi:.2f})")
        if not below_vwap:
            reasons.append("Price not below VWAP")
        if not volume_confirmed:
            reasons.append("No volume confirmation")
    return reasons
