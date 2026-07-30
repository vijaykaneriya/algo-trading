"""
services/live_strategy_runtime.py

LiveStrategyRuntime — the missing bridge between the Strategy Builder and
the live market-data pipeline. Registers a deployed builder-authored
strategy's BuilderStrategyEvaluator, routes real candles into it (see
_on_candle_complete, added in Phase 2), and forwards any non-HOLD Signal
into SignalEngine.publish_result() — which is all it takes to reach the
already-running, unmodified DecisionMonitor -> DecisionEngine -> Risk ->
Execution chain. Nothing downstream of SignalEngine changes.

This is NOT a third "registry" alongside StrategyManager (the generic
Strategy-ABC holder) or StrategyRegistryService (persistence/lifecycle)
— it *uses* StrategyManager.register()/remove() as the existing
bookkeeping primitive that already drives `is_registered`, and owns only
what neither of those has anywhere: which symbol each deployed strategy
watches, and its live runtime/health state.

Why symbol-aware routing can't just call StrategyManager.on_new_candle():
that method fans a candle out to EVERY registered strategy with no
symbol filter at all (Candle itself carries no symbol field) — fine for
a single always-on strategy, but calling it from a multi-symbol
CandleBuilder callback would feed every registered strategy candles for
symbols it has nothing to do with. This class keeps its own symbol-aware
table and calls each matching evaluator's on_new_candle() directly.
"""

import asyncio
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum

from loguru import logger

from src.domain.entities.candle import Candle
from src.domain.entities.interval import CandleInterval
from src.domain.entities.runtime_event import RuntimeEvent, RuntimeEventType
from src.domain.entities.signal import SignalType, StrategyResult
from src.domain.entities.strategy_status import StrategyHealth
from src.domain.entities.timeframe import Timeframe
from src.infrastructure.dhan.market_feed.models import Instrument
from src.services.candle_builder import CandleBuilder
from src.services.index_underlying_registry import IndexUnderlyingRegistry
from src.services.indicator_service import IndicatorService
from src.services.market_data_service import MarketDataService
from src.services.signal_engine import SignalEngine
from src.services.strategies.builder_strategy_evaluator import BuilderStrategyEvaluator
from src.services.strategy_manager import StrategyManager

RuntimeEventCallback = Callable[[RuntimeEvent], None]


class RuntimeState(str, Enum):
    """Not a builder_status/StrategyStatus competitor — a small, independent, non-persisted companion
    the candle subscriber checks, exactly like StrategyHealth is a non-persisted companion to StrategyStatus.
    The only code paths that ever set it are register()/pause()/resume()/stop() below."""

    ACTIVE = "ACTIVE"
    PAUSED = "PAUSED"
    STOPPED = "STOPPED"


@dataclass
class _RuntimeRegistration:
    name: str
    symbol: str
    evaluator: BuilderStrategyEvaluator
    state: RuntimeState = RuntimeState.ACTIVE
    last_candle_at: datetime | None = None
    last_signal: SignalType | None = None
    last_signal_at: datetime | None = None
    last_evaluation_time_ms: float | None = None
    signals_today: int = 0
    error_count: int = 0
    last_error: str | None = None
    last_error_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class StrategyRuntimeHealth:
    strategy_name: str
    symbol: str
    state: RuntimeState
    health: StrategyHealth
    last_candle_at: datetime | None
    last_signal: SignalType | None
    last_signal_at: datetime | None
    evaluation_time_ms: float | None
    signals_today: int
    error_count: int
    # No tick-arrival timestamp exists anywhere in this pipeline separate
    # from the candle's own timestamp, so "processing latency" can only
    # honestly mean the same thing evaluation_time_ms already measures —
    # not a fabricated second metric.
    processing_latency_ms: float | None


def _compute_health(state: RuntimeState, error_count: int) -> StrategyHealth:
    if state == RuntimeState.STOPPED:
        return StrategyHealth.OFFLINE
    if state == RuntimeState.PAUSED:
        return StrategyHealth.WARNING
    return StrategyHealth.ERROR if error_count > 0 else StrategyHealth.HEALTHY


def _to_health(reg: _RuntimeRegistration) -> StrategyRuntimeHealth:
    return StrategyRuntimeHealth(
        strategy_name=reg.name,
        symbol=reg.symbol,
        state=reg.state,
        health=_compute_health(reg.state, reg.error_count),
        last_candle_at=reg.last_candle_at,
        last_signal=reg.last_signal,
        last_signal_at=reg.last_signal_at,
        evaluation_time_ms=reg.last_evaluation_time_ms,
        signals_today=reg.signals_today,
        error_count=reg.error_count,
        processing_latency_ms=reg.last_evaluation_time_ms,
    )


class LiveStrategyRuntime:
    """Registers/unregisters/pauses/resumes deployed builder strategies and routes candles into them."""

    def __init__(
        self,
        strategy_manager: StrategyManager,
        indicator_service: IndicatorService,
        signal_engine: SignalEngine,
        candle_builder: CandleBuilder | None = None,
        *,
        timeframe: Timeframe,
        max_candle_history: int = 200,
        market_data_service: MarketDataService | None = None,
        underlying_registry: IndexUnderlyingRegistry | None = None,
    ) -> None:
        self._strategy_manager = strategy_manager
        self._indicator_service = indicator_service
        self._signal_engine = signal_engine
        self._timeframe = timeframe
        self._interval = CandleInterval(timeframe.value)  # same string values for every Timeframe SignalEngine/BuilderStrategyEvaluator actually supports — mirrors LiveSignalRouter's own idiom
        self._max_candle_history = max_candle_history
        self._registrations: dict[str, _RuntimeRegistration] = {}
        self._event_callbacks: list[RuntimeEventCallback] = []
        # Optional collaborators, same shape as every other optional dependency in this
        # codebase — without them, register() simply can't auto-subscribe (unchanged
        # behavior from before this existed: candles only arrive if something else
        # already subscribed the symbol).
        self._market_data_service = market_data_service
        self._underlying_registry = underlying_registry
        if candle_builder is not None:
            candle_builder.on_candle_complete(self._on_candle_complete)
        if market_data_service is not None:
            market_data_service.on_connect(self._on_market_data_connect)

    # ── Events ───────────────────────────────────────────────────

    def on_event(self, callback: RuntimeEventCallback) -> None:
        self._event_callbacks.append(callback)

    def _emit(self, event_type: RuntimeEventType, **payload) -> None:
        event = RuntimeEvent(event_type, payload)
        logger.debug(f"LiveStrategyRuntime: event {event_type.value} | {payload}")
        for callback in self._event_callbacks:
            try:
                callback(event)
            except Exception as exc:
                logger.error(f"LiveStrategyRuntime: on_event callback error: {exc}")

    # ── Lifecycle ────────────────────────────────────────────────

    def register(self, name: str, *, definition: dict, symbol: str | None, is_recovery: bool = False) -> bool:
        """
        Registers (and activates) a deployed strategy. Idempotent — a
        second call for an already-tracked name is a no-op returning True.
        Returns False, touching neither StrategyManager nor internal
        state, if `symbol` is missing — the caller (StrategyRegistryService)
        is responsible for still letting the DB-level transition succeed;
        `is_registered` (computed from StrategyManager membership) is the
        one honest signal for whether this actually did anything real.
        """
        if name in self._registrations:
            return True

        if not symbol:
            logger.warning(f"LiveStrategyRuntime: cannot register '{name}' — no symbol configured on this deployment")
            return False

        evaluator = BuilderStrategyEvaluator(
            name=name,
            definition=definition,
            symbol=symbol,
            timeframe=self._interval,
            indicator_service=self._indicator_service,
            max_candle_history=self._max_candle_history,
        )
        self._strategy_manager.register(evaluator)
        self._registrations[name] = _RuntimeRegistration(name=name, symbol=symbol, evaluator=evaluator)
        self._ensure_live_subscription(symbol)

        if is_recovery:
            self._emit(RuntimeEventType.STRATEGY_RECOVERED, strategy_name=name, symbol=symbol)
        else:
            self._emit(RuntimeEventType.STRATEGY_REGISTERED, strategy_name=name, symbol=symbol)
            self._emit(RuntimeEventType.STRATEGY_STARTED, strategy_name=name, symbol=symbol)
        return True

    async def _on_market_data_connect(self, reason: str) -> None:
        """
        Registered with MarketDataService.on_connect(). Needed because
        TradingOrchestrator.start() runs recovery (which calls register() for every
        already-deployed strategy) BEFORE market_data.connect() — so the very first
        _ensure_live_subscription() attempt at cold-start recovery always finds the feed
        not connected yet. Retrying every currently-tracked registration's symbol here
        covers that ordering gap, and any later reconnect, the same way.
        """
        for reg in list(self._registrations.values()):
            self._ensure_live_subscription(reg.symbol)

    def _ensure_live_subscription(self, symbol: str) -> None:
        """
        Best-effort: subscribe this deployed strategy's underlying to the live feed so
        CandleBuilder actually receives ticks for it — otherwise a registered strategy
        just sits there forever with no candle ever reaching _on_candle_complete().

        'ticker' mode specifically (LTP-only, no volume): confirmed against the live
        Dhan feed that IDX_I (index) segment ticks only arrive in ticker mode — 'quote'
        mode subscribes without error but silently produces no ticks for this segment.

        Only handles symbols this process can identify as a known index underlying via
        IndexUnderlyingRegistry.get_by_scrip() (the same reverse lookup DecisionMonitor's
        _legacy_market_selection() already uses). A non-index symbol (future equity/
        futures underlyings) is silently skipped here, unchanged from before this
        existed — same honest scope as register()'s own "no symbol configured" case.
        Fire-and-forget via asyncio.create_task() so register() itself stays synchronous
        (unchanged signature, unchanged call sites) even though subscribe() is async.
        """
        if self._market_data_service is None or self._underlying_registry is None:
            return
        try:
            scrip = int(symbol)
        except (TypeError, ValueError):
            return
        underlying_def = self._underlying_registry.get_by_scrip(scrip)
        if underlying_def is None:
            return

        async def _subscribe() -> None:
            try:
                if not self._market_data_service.is_connected:
                    logger.warning(
                        f"LiveStrategyRuntime: cannot subscribe underlying {symbol} — market data feed not connected"
                    )
                    return
                await self._market_data_service.subscribe(
                    [Instrument(exchange_segment=underlying_def.dhan_segment, security_id=symbol)], mode="ticker"
                )
            except Exception as exc:
                logger.error(f"LiveStrategyRuntime: failed to subscribe underlying {symbol}: {exc}")

        asyncio.create_task(_subscribe())

    def stop(self, name: str) -> None:
        """Unregisters and stops. No-op if not currently tracked."""
        if name not in self._registrations:
            return
        self._strategy_manager.remove(name)
        del self._registrations[name]
        self._emit(RuntimeEventType.STRATEGY_STOPPED, strategy_name=name)

    def pause(self, name: str) -> None:
        """
        Flips runtime state only — deliberately does NOT remove/re-register
        with StrategyManager. StrategyManager.register() calls
        strategy.initialize(), which resets BuilderStrategyEvaluator's
        candle history; re-registering on every pause/resume would
        silently wipe warm-up progress. No-op if not currently tracked.
        """
        reg = self._registrations.get(name)
        if reg is None:
            return
        reg.state = RuntimeState.PAUSED
        self._emit(RuntimeEventType.STRATEGY_PAUSED, strategy_name=name)

    def resume(self, name: str) -> None:
        reg = self._registrations.get(name)
        if reg is None:
            return
        reg.state = RuntimeState.ACTIVE
        self._emit(RuntimeEventType.STRATEGY_RESUMED, strategy_name=name)

    # ── Read accessors ───────────────────────────────────────────

    def find(self, name: str) -> StrategyRuntimeHealth | None:
        reg = self._registrations.get(name)
        return _to_health(reg) if reg is not None else None

    def find_all_active(self) -> list[StrategyRuntimeHealth]:
        return [_to_health(r) for r in self._registrations.values() if r.state == RuntimeState.ACTIVE]

    def get_health(self, name: str) -> StrategyRuntimeHealth | None:
        return self.find(name)

    def get_all_health(self) -> list[StrategyRuntimeHealth]:
        return [_to_health(r) for r in self._registrations.values()]

    # ── Candle routing ───────────────────────────────────────────

    def _on_candle_complete(self, symbol: str, timeframe: Timeframe, candle: Candle) -> None:
        """
        Registered with CandleBuilder.on_candle_complete() as a SECOND,
        independent subscriber alongside LiveSignalRouter's own — does not
        modify or replace it. CandleBuilder._emit() already wraps every
        subscriber (this one and LiveSignalRouter's) in its own
        try/except, so a bug here can never break candle processing for
        the other subscriber.

        Deliberately does NOT call StrategyManager.on_new_candle() — that
        method fans a candle out to every registered strategy with no
        symbol filter (Candle has no symbol field), which would
        cross-contaminate multi-symbol strategies. Each matching
        evaluator's on_new_candle() is called directly instead, using the
        runtime's own symbol-aware registration table.
        """
        if timeframe is not self._timeframe:
            return  # CandleBuilder may be tracking other timeframes too

        for reg in list(self._registrations.values()):
            if reg.symbol != symbol or reg.state is not RuntimeState.ACTIVE:
                continue

            start = time.monotonic()
            try:
                signal = reg.evaluator.on_new_candle(candle)
            except Exception as exc:
                reg.error_count += 1
                reg.last_error = str(exc)
                reg.last_error_at = datetime.now(timezone.utc)
                logger.error(f"LiveStrategyRuntime: strategy '{reg.name}' raised: {exc}")
                self._emit(RuntimeEventType.STRATEGY_ERROR, strategy_name=reg.name, symbol=symbol, error=str(exc))
                continue  # one broken strategy must never stop the others

            reg.last_candle_at = candle.timestamp
            reg.last_evaluation_time_ms = (time.monotonic() - start) * 1000
            self._emit(
                RuntimeEventType.STRATEGY_EVALUATED,
                strategy_name=reg.name,
                symbol=symbol,
                evaluation_time_ms=reg.last_evaluation_time_ms,
            )

            if signal.signal_type is SignalType.HOLD:
                continue

            reg.last_signal = signal.signal_type
            reg.last_signal_at = signal.timestamp
            reg.signals_today += 1
            try:
                self._signal_engine.publish_result(StrategyResult(strategy_name=reg.name, signal=signal))
            except Exception as exc:
                logger.error(f"LiveStrategyRuntime: publish_result failed for '{reg.name}': {exc}")
                continue
            self._emit(RuntimeEventType.SIGNAL_GENERATED, strategy_name=reg.name, symbol=symbol, signal_type=signal.signal_type.value)
