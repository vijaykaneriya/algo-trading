"""
services/decision_monitor.py

DecisionMonitor — bridges the previously-unconnected Signal -> Decision
hop (confirmed in the orchestrator audit: DecisionEngine.evaluate() had
exactly one caller in the whole codebase, POST /decision/evaluate; even
a working Decision->Risk->Execution auto-router only ever fired after a
human manually posted a decision request).

Unlike the other 5 Monitors (InstrumentMonitor/ScannerMonitor/
ContextMonitor/OrderMonitor/TradeMonitor), which are all poll-interval-
driven asyncio loops, this one is callback-driven — it reacts to
SignalEngine.on_signal() firing, rather than polling on a timer, because
a signal is itself already an event, not something to re-check
periodically. It keeps the same is_running/start/stop shape as every
other Monitor purely for orchestrator coordination consistency (uniform
start/stop across all of them), documented here rather than left as a
silent surprise.

Known, honest limitation: SignalEngine (frozen — Step 9) has no
unsubscribe/off_signal() method, so stop() cannot actually un-register
the callback; it sets is_running=False and the callback checks that flag
itself before doing anything, which is the same effect for every purpose
this monitor is used for (no double-routing once stopped), just not a
true removal of the subscription. A second start() after stop() does not
re-register a second callback (guarded by _subscribed).

Instrument Selection & Option Resolution Framework — two more optional
collaborators, strategy_registry and resolution_service, same shape as
persistence. When both are configured, _route_to_decision() resolves the
firing strategy's market_selection into a real contract (or a direct
underlying trade, or a legitimate skip) BEFORE building DecisionRequest
— see decision.py's DecisionRequest.resolved_candidate/is_option_trade
and instrument_resolution_service.py for what this actually fixes (a
raw underlying symbol never matched a real scanner candidate, so every
decision for a Strategy-Builder strategy was silently REJECTED).
Backward compatible in two layers: a strategy with no market_selection
at all (not Strategy-Builder-authored, e.g. the legacy Demo strategy)
skips resolution entirely, unchanged from before this framework; a
strategy with only the OLD raw symbol field (no underlying_type/
underlying/trading_instrument) is mapped, read-only, to an
UNDERLYING-mode resolution against a known index (see
_legacy_market_selection) rather than left on the broken path.
"""

import asyncio
from datetime import datetime, timezone

from loguru import logger

from src.domain.entities.decision import DecisionRequest
from src.domain.entities.signal import SignalType, StrategyResult
from src.services.decision_engine import DecisionEngine
from src.services.index_underlying_registry import IndexUnderlyingRegistry
from src.services.instrument_resolution_service import InstrumentResolutionService
from src.services.persistence_service import PersistenceService
from src.services.risk_context_builder import underlying_of
from src.services.signal_engine import SignalEngine
from src.services.strategy_registry_service import StrategyRegistryService


def _is_new_style(market_selection: dict) -> bool:
    return bool(market_selection.get("underlying")) and bool(market_selection.get("trading_instrument"))


def _legacy_market_selection(symbol: str, registry: IndexUnderlyingRegistry) -> dict | None:
    """Backward compatibility: an old-style raw symbol string (a Dhan security_id, e.g. "13")
    maps to an UNDERLYING-mode market_selection when it matches a known index — None when it
    genuinely can't be mapped (never happens for the strategies deployed through this codebase
    today, but stays honest rather than guessing)."""
    try:
        scrip = int(symbol)
    except (TypeError, ValueError):
        return None
    underlying_def = registry.get_by_scrip(scrip)
    if underlying_def is None:
        return None
    return {"underlying": underlying_def.code, "trading_instrument": "UNDERLYING"}


class DecisionMonitor:
    def __init__(
        self,
        signal_engine: SignalEngine,
        decision_engine: DecisionEngine,
        persistence: PersistenceService | None = None,
        strategy_registry: StrategyRegistryService | None = None,
        resolution_service: InstrumentResolutionService | None = None,
        underlying_registry: IndexUnderlyingRegistry | None = None,
    ) -> None:
        self._signal_engine = signal_engine
        self._decision_engine = decision_engine
        self._persistence = persistence  # Paper Trading Readiness — optional collaborator, same shape used throughout this codebase
        self._strategy_registry = strategy_registry  # Instrument Selection & Option Resolution Framework
        self._resolution_service = resolution_service
        self._underlying_registry = underlying_registry
        self._running = False
        self._subscribed = False

    @property
    def is_running(self) -> bool:
        return self._running

    async def start(self) -> None:
        if self._running:
            logger.info("DecisionMonitor: already running")
            return
        if not self._subscribed:
            self._signal_engine.on_signal(self._on_signal)
            self._subscribed = True
        self._running = True
        logger.info("DecisionMonitor: started (subscribed to SignalEngine.on_signal)")

    async def stop(self) -> None:
        if not self._running:
            logger.info("DecisionMonitor: already stopped")
            return
        self._running = False  # see module docstring — the on_signal subscription itself can't be un-registered
        logger.info("DecisionMonitor: stopped")

    def _on_signal(self, result: StrategyResult) -> None:
        if not self._running:
            return
        if result.signal.signal_type is SignalType.HOLD:
            return
        asyncio.create_task(self._route_to_decision(result))

    async def _route_to_decision(self, result: StrategyResult) -> None:
        try:
            signal = result.signal

            request_symbol = signal.symbol
            resolved_underlying = underlying_of(signal.symbol)
            resolved_candidate = None
            is_option_trade = True  # unchanged default when resolution isn't configured or doesn't apply

            market_selection = await self._market_selection_for(result.strategy_name)
            if market_selection is not None and self._resolution_service is not None:
                if not _is_new_style(market_selection) and self._underlying_registry is not None:
                    market_selection = _legacy_market_selection(signal.symbol, self._underlying_registry)

                if market_selection is not None:
                    outcome = await self._resolution_service.resolve(market_selection, signal.signal_type, datetime.now(timezone.utc))
                    if outcome.skipped_reason is not None:
                        logger.info(f"DecisionMonitor: signal skipped by instrument resolution | strategy={result.strategy_name} reason={outcome.skipped_reason}")
                        return
                    if outcome.failure_reason is not None:
                        logger.warning(f"DecisionMonitor: instrument resolution failed | strategy={result.strategy_name} symbol={signal.symbol} reason={outcome.failure_reason}")
                        return
                    if outcome.candidate is not None:
                        request_symbol = outcome.candidate.trading_symbol
                        resolved_candidate = outcome.candidate
                        is_option_trade = True
                    else:
                        is_option_trade = False  # UNDERLYING mode — no option contract to validate
                    if outcome.underlying_code is not None:
                        resolved_underlying = outcome.underlying_code

            request = DecisionRequest(
                strategy_name=result.strategy_name,
                underlying=resolved_underlying,
                symbol=request_symbol,
                signal_type=signal.signal_type,
                signal_timestamp=signal.timestamp,
                requested_at=datetime.now(timezone.utc),
                reasons=signal.reason,
                strategy_confidence=None,
                resolved_candidate=resolved_candidate,
                is_option_trade=is_option_trade,
            )
            decision = await self._decision_engine.evaluate(request)
            logger.info(f"DecisionMonitor: routed signal to decision | symbol={signal.symbol} status={decision.status.value}")
            if self._persistence is not None:
                try:
                    await self._persistence.record_decision(request, decision)
                except Exception as exc:
                    logger.error(f"DecisionMonitor: decision persistence failed for {signal.symbol}: {exc}")
        except Exception as exc:
            logger.error(f"DecisionMonitor: routing signal to decision failed for {result.signal.symbol}: {exc}")

    async def _market_selection_for(self, strategy_name: str) -> dict | None:
        """None means "nothing to resolve" — either no registry configured, the strategy
        isn't Strategy-Builder-authored (no builder_definition, e.g. the legacy Demo
        strategy), or it has no market_selection at all. Any of these fall through to the
        exact pre-framework behavior in _route_to_decision()."""
        if self._strategy_registry is None:
            return None
        try:
            strategy = await self._strategy_registry.get_strategy(strategy_name)
        except Exception as exc:
            logger.error(f"DecisionMonitor: strategy lookup failed for {strategy_name}: {exc}")
            return None
        if strategy is None or strategy.builder_definition is None:
            return None
        return strategy.builder_definition.get("market_selection")
