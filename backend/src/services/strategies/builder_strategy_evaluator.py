"""
services/strategies/builder_strategy_evaluator.py

BuilderStrategyEvaluator — a Strategy implementation that interprets a
Strategy Builder `builder_definition` (Entry + Confirmation rule
sections) instead of hardcoding one strategy's logic, the way
DemoStrategy/a future EMA-cross-specific class would. Delegates the
actual per-block/per-section logic to services/builder_rule_evaluator.py
— this class only owns candle history, indicator computation, and the
Entry/Confirmation combination rule.

NOT wired into StrategyManager by StrategyRegistryService.deploy()/
go_live() in this step — registering an instance here does not, by
itself, make it reachable by real market data (StrategyManager has no
caller of on_new_candle() in the live pipeline today; see this step's
plan for why that bridge is deliberately out of scope here). This class
is built and tested standalone, by feeding it synthetic candles directly,
exactly like DemoStrategy's own test coverage.

Single-symbol-scoped, matching every existing Strategy implementation —
the Strategy ABC has no symbol concept, so each implementer (including
DemoStrategy) carries it externally.
"""

from src.core.exceptions import ValidationError
from src.domain.entities.candle import Candle
from src.domain.entities.indicator import IndicatorPoint, MACDPoint
from src.domain.entities.interval import CandleInterval
from src.domain.entities.rule_evaluation_context import RuleEvaluationContext
from src.domain.entities.signal import Signal, SignalType
from src.domain.interfaces.strategy import Strategy
from src.services.builder_rule_evaluator import evaluate_section
from src.services.indicator_service import IndicatorService

_EMA_TYPES = {"EMA_CROSS"}
_RSI_TYPES = {"RSI"}
_MACD_TYPES = {"MACD"}
_VWAP_TYPES = {"VWAP"}


def _collect_indicator_requirements(entry_rules: dict, confirmation_rules: dict) -> tuple[set[int], set[int], set[tuple[int, int, int]], bool]:
    """Scans both sections' blocks once (at construction, not per-candle) for which indicator series this definition actually needs."""
    ema_periods: set[int] = set()
    rsi_periods: set[int] = set()
    macd_params: set[tuple[int, int, int]] = set()
    needs_vwap = False

    for section in (entry_rules, confirmation_rules):
        for block in (section or {}).get("blocks", []):
            block_type = block.get("type")
            params = block.get("params") or {}
            if block_type in _EMA_TYPES:
                ema_periods.add(int(params.get("fastPeriod", 9)))
                ema_periods.add(int(params.get("slowPeriod", 21)))
            elif block_type in _RSI_TYPES:
                rsi_periods.add(int(params.get("period", 14)))
            elif block_type in _MACD_TYPES:
                macd_params.add((int(params.get("fastPeriod", 12)), int(params.get("slowPeriod", 26)), int(params.get("signalPeriod", 9))))
            elif block_type in _VWAP_TYPES:
                needs_vwap = True

    return ema_periods, rsi_periods, macd_params, needs_vwap


class BuilderStrategyEvaluator(Strategy):
    """Interprets a builder_definition's Entry + Confirmation rules against real candle history."""

    def __init__(
        self,
        name: str,
        definition: dict,
        symbol: str,
        timeframe: CandleInterval,
        indicator_service: IndicatorService,
        max_candle_history: int = 200,
    ) -> None:
        self._name = name
        self._symbol = symbol
        self._timeframe = timeframe
        self._indicator_service = indicator_service
        self._max_candle_history = max_candle_history
        self._entry_rules = definition.get("entry_rules") or {}
        self._confirmation_rules = definition.get("confirmation_rules") or {}
        self._ema_periods, self._rsi_periods, self._macd_params, self._needs_vwap = _collect_indicator_requirements(
            self._entry_rules, self._confirmation_rules
        )
        self._history: list[Candle] = []

    @property
    def name(self) -> str:
        return self._name

    def initialize(self) -> None:
        self._history = []

    def on_new_candle(self, candle: Candle) -> Signal:
        self._history.append(candle)
        if len(self._history) > self._max_candle_history:
            self._history = self._history[-self._max_candle_history :]

        try:
            ctx = self._build_context()
        except ValidationError as exc:
            # Warm-up: not enough candle history yet for one or more
            # required indicators. Correct, expected behavior for a
            # freshly-deployed strategy — no backfill mechanism exists
            # anywhere in this codebase (not even for the shipped
            # LiveSignalRouter) — not a bug to work around here.
            return self._hold(candle, [f"Warming up ({exc})"])

        entry_result = evaluate_section(self._entry_rules, ctx)
        if not entry_result.passed:
            reasons = [r.reason for r in entry_result.block_results] or ["No entry rules configured"]
            return self._hold(candle, reasons)

        confirmation_blocks = self._confirmation_rules.get("blocks", [])
        if confirmation_blocks:
            confirmation_result = evaluate_section(self._confirmation_rules, ctx)
            if not confirmation_result.passed or confirmation_result.bias != entry_result.bias:
                reasons = ["Confirmation rules did not agree with the entry signal"]
                reasons += [r.reason for r in confirmation_result.block_results]
                return self._hold(candle, reasons)

        signal_type = SignalType.BUY_CALL if entry_result.bias == "BULLISH" else SignalType.BUY_PUT
        reasons = [r.reason for r in entry_result.block_results if r.passed]
        return Signal(signal_type=signal_type, symbol=self._symbol, timeframe=self._timeframe, timestamp=candle.timestamp, reason=reasons)

    def reset(self) -> None:
        self._history = []

    def _build_context(self) -> RuleEvaluationContext:
        candles = list(self._history)
        indicators: dict[str, list[IndicatorPoint]] = {}
        for period in self._ema_periods:
            indicators[f"EMA_{period}"] = self._indicator_service.calculate_ema(candles, period=period)
        for period in self._rsi_periods:
            indicators[f"RSI_{period}"] = self._indicator_service.calculate_rsi(candles, period=period)
        if self._needs_vwap:
            indicators["VWAP"] = self._indicator_service.calculate_vwap(candles)

        macd: dict[str, list[MACDPoint]] = {}
        for fast, slow, signal_period in self._macd_params:
            macd[f"MACD_{fast}_{slow}_{signal_period}"] = self._indicator_service.calculate_macd(
                candles, fast_period=fast, slow_period=slow, signal_period=signal_period
            )

        return RuleEvaluationContext(symbol=self._symbol, timeframe=self._timeframe, candles=candles, indicators=indicators, macd=macd)

    def _hold(self, candle: Candle, reasons: list[str]) -> Signal:
        return Signal(signal_type=SignalType.HOLD, symbol=self._symbol, timeframe=self._timeframe, timestamp=candle.timestamp, reason=reasons)
