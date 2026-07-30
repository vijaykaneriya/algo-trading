"""
services/trading_orchestrator.py

TradingOrchestrator — the Step 14 (14.1, per README numbering — Step 14
was already used for the PostgreSQL Persistence Layer) central workflow
coordinator. Owns NO business logic: every method here either (a) calls
an existing engine's existing public method, (b) starts/stops an
existing Monitor, or (c) marshals data between two already-built engines
(a TradeRequest/OrderRequest built from fields already sitting on a
DecisionResult/RiskEvent/CandidateInstrument — never a new decision).

What this class is a Mediator for (see class docstring sections below):
  1. Lifecycle — state machine, startup/shutdown sequencing.
  2. Recovery — invokes the existing (previously dead) RecoveryService.
  3. Monitor coordination — starts/stops all 5 existing Monitors uniformly.
  4. Session — derives TradingSessionState from MarketContextEngine's
     existing MarketSession (never recomputes market-clock boundaries).
  5. Health — aggregates existing status: IBroker.is_connected (where
     the interface exposes it), MarketDataService.is_connected,
     DatabaseAdminService.health_check() (reused, not reimplemented),
     each Monitor's is_running.
  6. Event routing (opt-in, OFF by default via
     OrchestratorConfig.auto_route_decisions) — subscribes to
     DecisionEngine's DECISION_APPROVED and RiskManager's RISK_APPROVED
     events and calls RiskManager.validate() / OrderExecutionEngine.execute()
     with data marshaled from already-computed results. Every actual
     decision (approve/reject, risk check, execution) is still made
     entirely inside RiskManager/OrderExecutionEngine — this class only
     decides WHEN to call them, using their own already-published events
     as the trigger, exactly as it does for every other "route events
     between engines" responsibility.

Position sizing note (be honest about the one real gap here): neither
DecisionResult nor any existing entity carries a sizing decision — that
capability doesn't exist anywhere in this codebase yet. When
auto_route_decisions is enabled, order quantity comes from
OrchestratorConfig.default_order_quantity, a flat placeholder documented
here and in orchestrator_config.py — NOT a sizing algorithm. Real
position sizing belongs in a future engine, not invented here.
"""

import asyncio
import time as time_module
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import datetime, timezone

from loguru import logger

from src.domain.entities.decision import DecisionStatus
from src.domain.entities.decision_event import DecisionEvent, DecisionEventType
from src.domain.entities.decision_result import DecisionResult
from src.domain.entities.market_session import MarketSession, TradingWindowStatus
from src.domain.entities.order import OrderRequest, OrderSide, OrderType
from src.domain.entities.orchestrator_event import OrchestratorEvent, OrchestratorEventType
from src.domain.entities.orchestrator_state import VALID_TRANSITIONS, OrchestratorState
from src.domain.entities.risk import TradeRequest
from src.domain.entities.risk_event import RiskEvent, RiskEventType
from src.domain.entities.trading_session import TradingSessionState, resolve_session_state
from src.domain.interfaces.broker import IBroker
from src.services.decision_engine import DecisionEngine
from src.services.market_context_engine import MarketContextEngine
from src.services.order_execution_engine import OrderExecutionEngine
from src.services.orchestrator_config import OrchestratorConfig
from src.services.recovery_service import RecoveryService
from src.services.risk_context_builder import build_risk_context, underlying_of
from src.services.scanner_engine import ScannerEngine
from src.services.trade_management_engine import TradeManagementEngine

OrchestratorEventCallback = Callable[[OrchestratorEvent], None]

# States in which swapping the active broker is safe — mirrors start()'s
# own guard (see start() below): no monitors/events are running yet, so
# nothing can be mid-flight against the broker being replaced.
SAFE_BROKER_SWITCH_STATES = frozenset({OrchestratorState.READY, OrchestratorState.STOPPED, OrchestratorState.FAILED})


class _MonitorLike:
    """Structural shape every one of the 5 existing Monitor classes already satisfies — see domain/interfaces/*."""

    @property
    def is_running(self) -> bool: ...
    async def start(self) -> None: ...
    async def stop(self) -> None: ...


@dataclass
class OrchestratorMetrics:
    startup_time_seconds: float | None = None
    recovery_time_seconds: float | None = None
    last_health_check_at: datetime | None = None
    events_routed: int = 0
    orders_auto_submitted: int = 0
    health_check_failures: int = 0


@dataclass
class HealthReport:
    healthy: bool
    broker_connected: bool | None
    market_data_connected: bool | None
    database_healthy: bool
    monitors: dict[str, bool] = field(default_factory=dict)
    checked_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class TradingOrchestrator:
    def __init__(
        self,
        *,
        broker: IBroker,
        recovery_service: RecoveryService,
        monitors: dict[str, _MonitorLike],
        decision_engine: DecisionEngine,
        risk_manager,  # IRiskManager — not type-hinted concretely to avoid a domain->services import here
        order_execution_engine: OrderExecutionEngine,
        trade_management_engine: TradeManagementEngine,
        market_context_engine: MarketContextEngine,
        scanner_engine: ScannerEngine,
        database_health_check: Callable[[], Awaitable[dict]],
        config: OrchestratorConfig,
        live_signal_router=None,  # LiveSignalRouter | None — opt-in, see auto_wire_market_data
        persistence=None,  # PersistenceService | None — Paper Trading Readiness, records auto-submitted orders; see _route_risk_to_execution()
        position_price_router=None,  # PositionPriceRouter | None — opt-in, same auto_wire_market_data gate as live_signal_router; see start()
    ) -> None:
        self._broker = broker
        self._recovery_service = recovery_service
        self._monitors = monitors
        self._decision_engine = decision_engine
        self._risk_manager = risk_manager
        self._order_execution_engine = order_execution_engine
        self._trade_management_engine = trade_management_engine
        self._market_context_engine = market_context_engine
        self._scanner_engine = scanner_engine
        self._database_health_check = database_health_check
        self._config = config
        self._live_signal_router = live_signal_router
        self._persistence = persistence
        self._position_price_router = position_price_router
        self._market_data_wired = False

        self._market_data = None  # attached later via attach_market_data_service() — see module docstring in api/dependencies/orchestrator.py
        self._state = OrchestratorState.INITIALIZING
        self._session_state: TradingSessionState | None = None
        self._trading_enabled = False
        self._event_callbacks: list[OrchestratorEventCallback] = []
        self._metrics = OrchestratorMetrics()
        self._last_health: HealthReport | None = None
        self._background_tasks: list[asyncio.Task] = []
        self._in_flight = 0
        self._pending_trade_requests: dict[str, TradeRequest] = {}
        self._events_subscribed = False
        self._broker_reconnect_attempts = 0

        self._transition(OrchestratorState.READY)

    # ── Public wiring hook (see api/dependencies/orchestrator.py) ──

    def attach_market_data_service(self, market_data_service) -> None:
        self._market_data = market_data_service

    def set_broker(self, broker: IBroker) -> None:
        """Swap the active broker (see api/v1/routes/broker.py's change-mode route) — the
        only place self._broker is reassigned after construction. Rejected outside
        SAFE_BROKER_SWITCH_STATES so a PAPER<->LIVE switch can never land mid-trade."""
        if self._state not in SAFE_BROKER_SWITCH_STATES:
            raise ValueError(f"Cannot switch broker while orchestrator is {self._state.value}")
        self._broker = broker
        self._broker_reconnect_attempts = 0
        logger.info(f"TradingOrchestrator: broker switched to {type(broker).__name__}")

    # ── State machine ───────────────────────────────────────────────

    @property
    def state(self) -> OrchestratorState:
        return self._state

    def _transition(self, new_state: OrchestratorState) -> None:
        allowed = VALID_TRANSITIONS.get(self._state, frozenset())
        if new_state != self._state and new_state not in allowed:
            raise ValueError(f"TradingOrchestrator: invalid state transition {self._state.value} -> {new_state.value}")
        old_state = self._state
        self._state = new_state
        logger.info(f"TradingOrchestrator: state {old_state.value} -> {new_state.value}")
        self._emit(OrchestratorEventType.STATE_CHANGED, old_state=old_state.value, new_state=new_state.value)

    def on_event(self, callback: OrchestratorEventCallback) -> None:
        self._event_callbacks.append(callback)

    def _emit(self, event_type: OrchestratorEventType, **payload) -> None:
        event = OrchestratorEvent(event_type, payload)
        for callback in self._event_callbacks:
            try:
                callback(event)
            except Exception as exc:
                logger.error(f"TradingOrchestrator: on_event callback error: {exc}")

    # ── Startup sequence ─────────────────────────────────────────────

    async def start(self) -> None:
        if self._state not in (OrchestratorState.READY, OrchestratorState.STOPPED, OrchestratorState.FAILED):
            logger.info(f"TradingOrchestrator: start() ignored, already {self._state.value}")
            return

        started_at = time_module.monotonic()
        self._transition(OrchestratorState.STARTING)

        try:
            logger.info("TradingOrchestrator: initializing broker")
            await self._broker.start()
            self._emit(OrchestratorEventType.BROKER_CONNECTED, mode=type(self._broker).__name__)
        except Exception as exc:
            logger.error(f"TradingOrchestrator: broker.start() failed — fatal: {exc}")
            self._transition(OrchestratorState.FAILED)
            return

        if self._config.auto_recovery:
            await self._recover(started_at)
            if self._state is OrchestratorState.FAILED:
                return

        if self._market_data is not None:
            try:
                await self._market_data.connect()
            except Exception as exc:
                # Restartable, not fatal — market data can reconnect later
                # (see _health_loop/reconnect handling); the rest of
                # startup must still proceed.
                logger.error(f"TradingOrchestrator: market_data.connect() failed (continuing, restartable): {exc}")

            if self._config.auto_wire_market_data and not self._market_data_wired:
                if self._live_signal_router is not None:
                    self._market_data.on_tick(self._live_signal_router.handle_tick)
                    logger.info("TradingOrchestrator: wired MarketDataService ticks -> LiveSignalRouter (auto_wire_market_data=True)")
                if self._position_price_router is not None:
                    self._market_data.on_tick(self._position_price_router.handle_tick)
                    logger.info("TradingOrchestrator: wired MarketDataService ticks -> PositionPriceRouter (auto_wire_market_data=True)")
                self._market_data_wired = True

        await self._start_monitors()
        self._subscribe_events()
        self._trading_enabled = True

        self._transition(OrchestratorState.RUNNING)
        self._metrics.startup_time_seconds = time_module.monotonic() - started_at
        logger.info(f"TradingOrchestrator: startup complete in {self._metrics.startup_time_seconds:.2f}s")

        self._background_tasks.append(asyncio.create_task(self._health_loop(), name="orchestrator_health"))
        self._background_tasks.append(asyncio.create_task(self._session_loop(), name="orchestrator_session"))
        self._background_tasks.append(asyncio.create_task(self._reconnect_loop(), name="orchestrator_reconnect"))

    async def _recover(self, started_at: float) -> None:
        self._transition(OrchestratorState.RECOVERING)
        self._emit(OrchestratorEventType.RECOVERY_STARTED)
        recovery_started = time_module.monotonic()
        try:
            summary = await self._recovery_service.recover()
            self._metrics.recovery_time_seconds = time_module.monotonic() - recovery_started
            self._emit(OrchestratorEventType.RECOVERY_COMPLETED, summary=summary)
            logger.info(f"TradingOrchestrator: recovery complete in {self._metrics.recovery_time_seconds:.2f}s | {summary}")
            self._transition(OrchestratorState.STARTING)  # continue the startup sequence (monitors/events still pending)
        except Exception as exc:
            logger.error(f"TradingOrchestrator: recovery failed — fatal: {exc}")
            self._transition(OrchestratorState.FAILED)

    # ── Shutdown sequence ─────────────────────────────────────────────

    async def stop(self) -> None:
        if self._state in (OrchestratorState.STOPPED, OrchestratorState.STOPPING):
            logger.info(f"TradingOrchestrator: stop() ignored, already {self._state.value}")
            return

        self._transition(OrchestratorState.STOPPING)
        self._trading_enabled = False  # disable new trading first

        waited = 0.0
        while self._in_flight > 0 and waited < self._config.shutdown_timeout_seconds:
            await asyncio.sleep(0.1)
            waited += 0.1
        if self._in_flight > 0:
            logger.warning(f"TradingOrchestrator: shutdown timeout with {self._in_flight} in-flight routing task(s) still active")

        for task in self._background_tasks:
            task.cancel()
        self._background_tasks.clear()

        await self._stop_monitors()

        try:
            await self._broker.stop()
        except Exception as exc:
            logger.error(f"TradingOrchestrator: broker.stop() failed during shutdown: {exc}")

        if self._market_data is not None and self._market_data.is_connected:
            try:
                await self._market_data.disconnect()
            except Exception as exc:
                logger.error(f"TradingOrchestrator: market_data.disconnect() failed during shutdown: {exc}")

        # Database close is owned by app.py's lifespan (already runs after
        # this call in the shutdown sequence) — not duplicated here.
        self._transition(OrchestratorState.STOPPED)
        logger.info("TradingOrchestrator: shutdown complete")

    # ── Pause / resume ───────────────────────────────────────────────

    async def pause(self) -> None:
        if self._state is not OrchestratorState.RUNNING:
            raise ValueError(f"Cannot pause from state {self._state.value}")
        self._trading_enabled = False
        self._transition(OrchestratorState.PAUSED)
        self._emit(OrchestratorEventType.TRADING_PAUSED)

    async def resume(self) -> None:
        if self._state is not OrchestratorState.PAUSED:
            raise ValueError(f"Cannot resume from state {self._state.value}")
        self._trading_enabled = True
        self._transition(OrchestratorState.RUNNING)
        self._emit(OrchestratorEventType.TRADING_RESUMED)

    async def recover_now(self) -> dict:
        """Manual re-trigger of recovery (POST /orchestrator/recover) — does not change orchestrator state."""
        return await self._recovery_service.recover()

    # ── Monitor coordination ─────────────────────────────────────────

    async def _start_monitors(self) -> None:
        for name, monitor in self._monitors.items():
            try:
                await monitor.start()
                self._emit(OrchestratorEventType.MONITOR_STARTED, monitor=name)
            except Exception as exc:
                # Restartable: one monitor failing to start degrades that
                # module's coverage but must not abort the whole startup.
                logger.error(f"TradingOrchestrator: monitor '{name}' failed to start (continuing): {exc}")
                self._emit(OrchestratorEventType.ENGINE_FAILURE, monitor=name, error=str(exc))

    async def _stop_monitors(self) -> None:
        for name, monitor in reversed(list(self._monitors.items())):
            try:
                await monitor.stop()
                self._emit(OrchestratorEventType.MONITOR_STOPPED, monitor=name)
            except Exception as exc:
                logger.error(f"TradingOrchestrator: monitor '{name}' failed to stop (continuing): {exc}")

    # ── Session ──────────────────────────────────────────────────────

    @property
    def trading_enabled(self) -> bool:
        return self._trading_enabled

    @property
    def session_state(self) -> TradingSessionState | None:
        return self._session_state

    def _update_session(self) -> None:
        snapshot = self._market_context_engine.get_current()
        market_session = snapshot.session if snapshot is not None else MarketSession.PRE_OPEN
        trading_window = snapshot.trading_window if snapshot is not None else TradingWindowStatus.BLOCKED
        new_session = resolve_session_state(market_session, trading_window)
        if new_session != self._session_state:
            old = self._session_state
            self._session_state = new_session
            logger.info(f"TradingOrchestrator: session {old.value if old else None} -> {new_session.value}")
            self._emit(OrchestratorEventType.SESSION_CHANGED, old_session=old.value if old else None, new_session=new_session.value)

    async def _session_loop(self) -> None:
        while True:
            try:
                self._update_session()
            except Exception as exc:
                logger.error(f"TradingOrchestrator: session update failed: {exc}")
            await asyncio.sleep(self._config.session_poll_interval_seconds)

    # ── Health ───────────────────────────────────────────────────────

    async def get_health(self) -> HealthReport:
        broker_connected = getattr(self._broker, "is_connected", None)
        market_data_connected = self._market_data.is_connected if self._market_data is not None else None

        try:
            db_result = await self._database_health_check()
            database_healthy = bool(db_result.get("healthy", False))
        except Exception as exc:
            logger.error(f"TradingOrchestrator: database health check failed: {exc}")
            database_healthy = False

        monitors_health = {name: monitor.is_running for name, monitor in self._monitors.items()}

        healthy = database_healthy and (broker_connected is not False)
        report = HealthReport(
            healthy=healthy,
            broker_connected=broker_connected,
            market_data_connected=market_data_connected,
            database_healthy=database_healthy,
            monitors=monitors_health,
        )
        self._last_health = report
        self._metrics.last_health_check_at = report.checked_at
        if not healthy:
            self._metrics.health_check_failures += 1
        return report

    async def _health_loop(self) -> None:
        while True:
            try:
                report = await self.get_health()
                self._emit(OrchestratorEventType.HEALTH_CHECK_COMPLETED, healthy=report.healthy)
            except Exception as exc:
                logger.error(f"TradingOrchestrator: health loop failed: {exc}")
            await asyncio.sleep(self._config.health_check_interval_seconds)

    # ── Broker reconnect (failure handling) ─────────────────────────
    #
    # Scoped to the broker only. MarketDataService already runs its own
    # internal reconnect loop with backoff (services/market_data_service.py
    # ::_connection_loop) — its connect() guards against being called again
    # while CONNECTED or CONNECTING, but NOT while mid-internal-retry
    # (state RECONNECTING is a third state connect() doesn't check), so
    # calling connect() from here during that window could start a second,
    # duplicate listen loop. Doing this safely needs a small addition to
    # MarketDataService's own public state surface first — out of scope
    # for this fix. Broker reconnection has no such risk: DhanBroker.start()
    # /PaperBroker.start() are both a single idempotent check-and-return,
    # never their own background retry loop.

    async def _reconnect_loop(self) -> None:
        while True:
            await asyncio.sleep(self._config.reconnect_interval_seconds)
            try:
                await self._attempt_broker_reconnect()
            except Exception as exc:
                logger.error(f"TradingOrchestrator: reconnect loop failed: {exc}")

    async def _attempt_broker_reconnect(self) -> None:
        connected = getattr(self._broker, "is_connected", None)
        if connected is not False:
            # True (already connected) or None (broker type doesn't expose
            # connectivity, e.g. PaperBroker) — nothing to reconnect.
            self._broker_reconnect_attempts = 0
            return
        if self._broker_reconnect_attempts >= self._config.max_retry_count:
            return  # already gave up — logged once below when the threshold was first hit

        self._broker_reconnect_attempts += 1
        logger.warning(
            f"TradingOrchestrator: broker disconnected — reconnect attempt "
            f"{self._broker_reconnect_attempts}/{self._config.max_retry_count}"
        )
        try:
            await self._broker.start()
        except Exception as exc:
            logger.error(f"TradingOrchestrator: broker reconnect attempt failed: {exc}")
            if self._broker_reconnect_attempts >= self._config.max_retry_count:
                logger.error(f"TradingOrchestrator: broker reconnect gave up after {self._config.max_retry_count} attempts")
                self._emit(OrchestratorEventType.ENGINE_FAILURE, component="broker", error=str(exc))
            return

        if getattr(self._broker, "is_connected", True):
            logger.info("TradingOrchestrator: broker reconnected")
            self._emit(OrchestratorEventType.BROKER_CONNECTED, mode=type(self._broker).__name__, reconnected=True)
            self._broker_reconnect_attempts = 0

    # ── Metrics ──────────────────────────────────────────────────────

    def get_metrics(self) -> dict:
        return {
            "startup_time_seconds": self._metrics.startup_time_seconds,
            "recovery_time_seconds": self._metrics.recovery_time_seconds,
            "last_health_check_at": self._metrics.last_health_check_at.isoformat() if self._metrics.last_health_check_at else None,
            "events_routed": self._metrics.events_routed,
            "orders_auto_submitted": self._metrics.orders_auto_submitted,
            "health_check_failures": self._metrics.health_check_failures,
            "orders_processed": len(self._order_execution_engine.get_history()),
            "trades_managed": len(self._trade_management_engine.get_open_trades()) + len(self._trade_management_engine.get_trade_history()),
        }

    # ── Event routing (opt-in — OrchestratorConfig.auto_route_decisions) ──

    def _subscribe_events(self) -> None:
        if self._events_subscribed:
            return
        self._events_subscribed = True

        # Always subscribed, for events_routed metrics / structured
        # logging regardless of auto-routing — pure observability.
        self._decision_engine.on_event(self._count_event)
        self._risk_manager.on_event(self._count_event)
        self._order_execution_engine.on_event(self._count_event)
        self._trade_management_engine.on_event(self._count_event)
        self._scanner_engine.on_event(self._count_event)
        self._market_context_engine.on_event(self._count_event)

        if self._config.auto_route_decisions:
            self._decision_engine.on_event(self._on_decision_event)
            self._risk_manager.on_event(self._on_risk_event)
            logger.warning("TradingOrchestrator: auto_route_decisions=True — DECISION_APPROVED will auto-submit real orders")

    def _count_event(self, _event) -> None:
        self._metrics.events_routed += 1

    def _on_decision_event(self, event: DecisionEvent) -> None:
        if event.event_type is not DecisionEventType.DECISION_APPROVED or not self._trading_enabled:
            return
        if self._session_state is not None and not self._session_state.allows_new_entries:
            logger.info(f"TradingOrchestrator: DECISION_APPROVED for {event.payload.get('symbol')} ignored — session={self._session_state.value}")
            return
        self._in_flight += 1
        asyncio.create_task(self._route_decision_to_risk(event))

    async def _route_decision_to_risk(self, event: DecisionEvent) -> None:
        try:
            result = self._decision_engine.get_current()
            symbol = event.payload.get("symbol")
            if result is None or result.status is not DecisionStatus.APPROVED or result.instrument != symbol:
                return

            trade_request = TradeRequest(
                symbol=result.instrument,
                quantity=self._config.default_order_quantity,
                reference_price=self._reference_price_for(result),
                stop_loss_percent=self._config.default_stop_loss_percent,
                strategy_name=result.strategy_name,
                signal_timestamp=result.decision_timestamp,
                requested_at=datetime.now(timezone.utc),
                underlying=result.underlying or underlying_of(result.instrument),
                expiry=result.expiry,
                lot_size=1,
                is_intraday=True,
                security_id=result.security_id,
                exchange_segment=result.exchange_segment,
            )
            self._pending_trade_requests[symbol] = trade_request

            context = await build_risk_context(self._broker, self._market_context_engine)
            await self._risk_manager.validate(trade_request, context)
        except Exception as exc:
            logger.error(f"TradingOrchestrator: decision->risk routing failed for {event.payload}: {exc}")
        finally:
            self._in_flight -= 1

    def _on_risk_event(self, event: RiskEvent) -> None:
        symbol = event.payload.get("symbol")
        trade_request = self._pending_trade_requests.pop(symbol, None) if symbol else None
        if event.event_type is not RiskEventType.RISK_APPROVED or trade_request is None or not self._trading_enabled:
            return
        self._in_flight += 1
        asyncio.create_task(self._route_risk_to_execution(trade_request))

    async def _route_risk_to_execution(self, trade_request: TradeRequest) -> None:
        try:
            order_request = OrderRequest(
                symbol=trade_request.symbol,
                side=OrderSide.BUY,
                order_type=OrderType.MARKET,
                quantity=trade_request.quantity,
                strategy_name=trade_request.strategy_name,
                reference_price=trade_request.reference_price,
                stop_loss_percent=trade_request.stop_loss_percent,
                security_id=trade_request.security_id,
                exchange=trade_request.exchange_segment,
            )
            result = await self._order_execution_engine.execute(order_request)
            self._metrics.orders_auto_submitted += 1
            logger.info(f"TradingOrchestrator: auto-submitted order | symbol={trade_request.symbol} status={result.order.status.value}")
            if self._persistence is not None:
                # Paper Trading Readiness: mirrors POST /execution/execute's own
                # record_order() call — the two are independent call sites of
                # OrderExecutionEngine.execute(), each persisting exactly once,
                # so there's no double-write between manual and automated orders.
                try:
                    await self._persistence.record_order(result.order)
                except Exception as exc:
                    logger.error(f"TradingOrchestrator: order persistence failed for {trade_request.symbol}: {exc}")
        except Exception as exc:
            logger.error(f"TradingOrchestrator: risk->execution routing failed for {trade_request.symbol}: {exc}")
        finally:
            self._in_flight -= 1

    def _reference_price_for(self, result: DecisionResult) -> float:
        """Prefers the LTP DecisionEngine already resolved for this exact instrument
        at decision time (InstrumentResolutionService's live option-chain fetch, or
        the Scanner-pool candidate DecisionEngine matched against — see
        DecisionEngine._build_result()) over re-querying the Scanner's currently
        ACCEPTED-only candidate pool, which covers a different, much narrower set
        of symbols (only those that passed every scanner filter this cycle) and is
        not a general price lookup for an already-decided instrument.
        """
        if result.reference_price is not None and result.reference_price > 0:
            return result.reference_price
        symbol = result.instrument
        for candidate in self._scanner_engine.get_candidates():
            if candidate.trading_symbol == symbol and candidate.ltp is not None:
                return candidate.ltp
        logger.warning(f"TradingOrchestrator: no resolved or scanner candidate LTP found for '{symbol}' — reference_price=0.0")
        return 0.0
