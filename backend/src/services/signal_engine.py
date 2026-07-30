"""
services/signal_engine.py

SignalEngine — evaluates pre-computed candle + indicator data against a
registered strategy and returns BUY_CALL / BUY_PUT / HOLD.

Why this design?
  - Single Responsibility: this class only evaluates data it's handed. It
    never fetches candles (HistoricalDataService's job) and never computes
    indicators (IndicatorService's job) — it doesn't even import either of
    those services. That's also what satisfies "must not know anything
    about Dhan APIs": there's nothing Dhan-shaped anywhere in this file.
  - Dependency Inversion: depends only on the SignalEvaluator abstraction.
    Adding a new strategy is register(NewEvaluator()) — nothing here changes.
  - Dependency Inversion via callback: on_signal() lets callers react to
    genuinely new signals without SignalEngine knowing who's listening —
    the same pattern MarketDataService/CandleBuilder already use.

What this does NOT do:
  - No order placement, no Dhan Trading API calls, no paper trading, no
    risk management — evaluation only.
"""

from collections.abc import Callable
from datetime import datetime, timezone

from loguru import logger

from src.core.exceptions import ValidationError
from src.domain.entities.candle import Candle
from src.domain.entities.indicator import IndicatorPoint
from src.domain.entities.interval import CandleInterval
from src.domain.entities.signal import StrategyResult
from src.domain.entities.signal_context import SignalContext
from src.domain.interfaces.signal_evaluator import SignalEvaluator

SignalCallback = Callable[[StrategyResult], None]


class SignalEngine:
    """Registers SignalEvaluators and runs the requested one against a data snapshot."""

    def __init__(self) -> None:
        self._evaluators: dict[str, SignalEvaluator] = {}
        self._last_evaluated: dict[tuple[str, CandleInterval, str], datetime] = {}
        self._signal_callbacks: list[SignalCallback] = []

    def register(self, evaluator: SignalEvaluator) -> None:
        """Register a strategy. Raises ValueError if the name is already taken."""
        if evaluator.name in self._evaluators:
            raise ValueError(f"SignalEvaluator '{evaluator.name}' is already registered")
        self._evaluators[evaluator.name] = evaluator
        logger.info(f"SignalEngine: registered evaluator '{evaluator.name}'")

    def list_strategies(self) -> list[str]:
        return list(self._evaluators.keys())

    def on_signal(self, callback: SignalCallback) -> None:
        """
        Register a callback fired only when evaluate() produces a signal for
        a candle it hasn't seen before for that (symbol, timeframe, strategy)
        — repeat calls for the same closed candle never re-fire this.
        """
        self._signal_callbacks.append(callback)

    @staticmethod
    def ensure_closed_candles(candles: list[Candle], timeframe: CandleInterval) -> list[Candle]:
        """
        Drop the trailing candle if its bucket hasn't fully elapsed yet.

        Dhan's intraday historical endpoint can return a still-forming last
        candle when `to_date` is close to "now" — evaluating that candle
        would mean the signal changes retroactively as more trades come in.
        Call this BEFORE computing indicators, not after: an indicator
        series computed over a still-forming candle has already baked a
        value into its smoothing that shouldn't have been there yet.
        """
        if not candles:
            return candles
        last = candles[-1]
        if last.timestamp + timeframe.duration > datetime.now(timezone.utc):
            logger.debug(
                f"SignalEngine: dropped still-forming trailing candle | "
                f"bucket_start={last.timestamp.isoformat()} timeframe={timeframe.value}"
            )
            return candles[:-1]
        return candles

    def evaluate(
        self,
        *,
        strategy_name: str,
        symbol: str,
        timeframe: CandleInterval,
        candles: list[Candle],
        ema_fast: list[IndicatorPoint],
        ema_slow: list[IndicatorPoint],
        rsi: list[IndicatorPoint],
        vwap: list[IndicatorPoint],
    ) -> StrategyResult:
        """
        Evaluate `strategy_name` against the latest closed candle.

        `candles` must already be closed-only (see ensure_closed_candles)
        and every indicator series must have been computed over exactly
        that candle list, so each series' last two points align with
        candles[-1] and candles[-2].
        """
        evaluator = self._evaluators.get(strategy_name)
        if evaluator is None:
            raise ValidationError(
                f"Unknown strategy '{strategy_name}'. Registered: {self.list_strategies()}"
            )

        if len(candles) < 2:
            raise ValidationError(
                f"{evaluator.name}: need at least 2 closed candles to evaluate, got {len(candles)}"
            )

        context = _build_context(symbol, timeframe, candles, ema_fast, ema_slow, rsi, vwap)
        signal = evaluator.evaluate(context)
        result = StrategyResult(strategy_name=evaluator.name, signal=signal)

        key = (symbol, timeframe, evaluator.name)
        candle_ts = context.candle.timestamp
        if self._last_evaluated.get(key) == candle_ts:
            logger.debug(
                f"SignalEngine: duplicate evaluation for already-seen candle | "
                f"symbol={symbol} timeframe={timeframe.value} strategy={evaluator.name} "
                f"candle={candle_ts.isoformat()} — signal={signal.signal_type.value} (not re-emitted)"
            )
            return result

        self._last_evaluated[key] = candle_ts
        logger.info(
            f"SignalEngine: {signal.signal_type.value} | strategy={evaluator.name} "
            f"symbol={symbol} timeframe={timeframe.value} candle={candle_ts.isoformat()} "
            f"reasons={signal.reason}"
        )
        self._emit(result)
        return result

    def publish_result(self, result: StrategyResult) -> None:
        """
        Routes an already-evaluated StrategyResult through the same
        on_signal() subscriber list evaluate() uses — for callers
        (LiveStrategyRuntime) that evaluate a Strategy directly rather
        than through the SignalEvaluator/SignalContext path evaluate() is
        built around. Doesn't touch _last_evaluated (that dedup only
        means something for evaluate()'s repeated-candle case) and
        doesn't require result.strategy_name to be a registered
        SignalEvaluator.
        """
        self._emit(result)

    def _emit(self, result: StrategyResult) -> None:
        for callback in self._signal_callbacks:
            try:
                callback(result)
            except Exception as exc:
                logger.error(f"SignalEngine: on_signal callback error: {exc}")


def _build_context(
    symbol: str,
    timeframe: CandleInterval,
    candles: list[Candle],
    ema_fast: list[IndicatorPoint],
    ema_slow: list[IndicatorPoint],
    rsi: list[IndicatorPoint],
    vwap: list[IndicatorPoint],
) -> SignalContext:
    for label, series in (("EMA_fast", ema_fast), ("EMA_slow", ema_slow), ("RSI", rsi), ("VWAP", vwap)):
        if len(series) < 2:
            raise ValidationError(
                f"{label}: need at least 2 points to evaluate a crossover/comparison, got {len(series)}"
            )

    return SignalContext(
        symbol=symbol,
        timeframe=timeframe,
        candle=candles[-1],
        previous_candle=candles[-2],
        ema_fast=ema_fast[-1].value,
        ema_fast_previous=ema_fast[-2].value,
        ema_slow=ema_slow[-1].value,
        ema_slow_previous=ema_slow[-2].value,
        rsi=rsi[-1].value,
        vwap=vwap[-1].value,
    )
