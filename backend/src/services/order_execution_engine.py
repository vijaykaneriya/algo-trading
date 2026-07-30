"""
services/order_execution_engine.py

OrderExecutionEngine — converts an approved OrderRequest into a broker
order and tracks it through to a terminal OrderStatus. The ONLY new
orchestrator this step adds; broker selection, risk validation, and
everything downstream of a filled order (position/P&L management) are
explicitly out of scope — see this module's own "Must NOT" list in the
Step 12 spec.

Depends on IBroker only — never a concrete PaperBroker/DhanBroker import
— identical Dependency Inversion discipline as TradingEngine (Step 10)
and every engine since. Broker switching is still TRADING_MODE, in
api/dependencies/broker.py, unchanged.

Retry semantics respect DhanBroker's own documented safety rule (never
blindly retry a mutating call): retry applies ONLY when
IBroker.place_order() itself raises — i.e. the call never reached, or
never got an answer from, the broker at all. A call that RETURNS an
Order(status=REJECTED) is a real, already-processed broker decision and
is never retried, matching IBroker's own interface contract ("place_order
always returns an Order... only truly unexpected failures raise").

Notifying Trade Management reuses TradeManagementEngine.reconcile() —
its own existing, documented mechanism (built Step 13) for adopting
broker-side positions it doesn't yet track — rather than adding a new
push-notification method to a frozen engine.
"""

import asyncio
import uuid
from collections import deque
from collections.abc import Callable
from datetime import datetime, timezone

from loguru import logger

from src.domain.entities.execution import VALID_PHASE_TRANSITIONS, ExecutionPhase, ExecutionResult
from src.domain.entities.execution_event import ExecutionEvent, ExecutionEventType
from src.domain.entities.order import Order, OrderRequest, OrderStatus, OrderType
from src.domain.interfaces.broker import IBroker
from src.services.execution_configuration import ExecutionConfiguration
from src.services.trade_management_engine import TradeManagementEngine

ExecutionEventCallback = Callable[[ExecutionEvent], None]

# Legacy synonym normalization — see domain/entities/order.py's docstring
# on OPEN/ACCEPTED: DhanBroker's own _DHAN_STATUS_MAP (unmodified) still
# produces OPEN; this engine treats it identically to ACCEPTED without
# touching that mapping.
_ACCEPTED_STATUSES = frozenset({OrderStatus.OPEN, OrderStatus.ACCEPTED})


class OrderExecutionEngine:
    def __init__(
        self,
        broker: IBroker,
        config: ExecutionConfiguration,
        trade_management_engine: TradeManagementEngine | None = None,
    ) -> None:
        self._broker = broker
        self._config = config
        self._trade_management_engine = trade_management_engine
        self._executions: dict[str, ExecutionResult] = {}  # trade_id -> latest ExecutionResult
        self._history: deque[ExecutionResult] = deque(maxlen=config.history_max_size)
        self._event_callbacks: list[ExecutionEventCallback] = []

    def on_event(self, callback: ExecutionEventCallback) -> None:
        self._event_callbacks.append(callback)

    def get_execution(self, trade_id: str) -> ExecutionResult | None:
        return self._executions.get(trade_id)

    def get_all_orders(self) -> list[ExecutionResult]:
        return list(self._executions.values())

    def get_history(self, limit: int | None = None) -> list[ExecutionResult]:
        history = list(self._history)
        return history[-limit:] if limit is not None else history

    async def execute(self, request: OrderRequest) -> ExecutionResult:
        trade_id = request.trade_id or _new_trade_id()
        execution_id = _new_execution_id()

        phase = self._advance(ExecutionPhase.CREATED, ExecutionPhase.VALIDATING)

        validation_error = self._validate(request)
        if validation_error is not None:
            order = _placeholder_order(request, OrderStatus.REJECTED, validation_error)
            result = ExecutionResult(
                execution_id, trade_id, order, self._advance(phase, ExecutionPhase.COMPLETED),
                completed_at=_now(), error_message=validation_error,
            )
            self._finish(result, ExecutionEventType.ORDER_REJECTED)
            return result

        phase = self._advance(phase, ExecutionPhase.SUBMITTING)
        submitted_at = _now()
        order, retry_count, error_message = await self._submit_with_retry(request)

        if order is None:
            placeholder = _placeholder_order(request, OrderStatus.FAILED, error_message)
            result = ExecutionResult(
                execution_id, trade_id, placeholder, self._advance(phase, ExecutionPhase.COMPLETED),
                submitted_at=submitted_at, completed_at=_now(), retry_count=retry_count, error_message=error_message,
            )
            self._finish(result, ExecutionEventType.ORDER_FAILED)
            return result

        phase = self._advance(phase, ExecutionPhase.MONITORING)
        result = ExecutionResult(execution_id, trade_id, order, phase, submitted_at=submitted_at, retry_count=retry_count)
        self._executions[trade_id] = result
        self._emit(ExecutionEventType.ORDER_SUBMITTED, result)

        normalized = _normalize(order.status)
        if normalized in _ACCEPTED_STATUSES:
            result.accepted_at = _now()
            self._emit(ExecutionEventType.ORDER_ACCEPTED, result)
        elif order.status == OrderStatus.PARTIALLY_FILLED:
            self._emit(ExecutionEventType.ORDER_PARTIALLY_FILLED, result)

        if order.status == OrderStatus.REJECTED:
            result.phase = self._advance(result.phase, ExecutionPhase.COMPLETED)
            result.completed_at = _now()
            self._finish(result, ExecutionEventType.ORDER_REJECTED)
            return result

        if order.status == OrderStatus.FILLED:
            result.phase = self._advance(result.phase, ExecutionPhase.COMPLETED)
            result.completed_at = _now()
            await self._notify_trade_management(result)
            self._finish(result, ExecutionEventType.ORDER_FILLED)
            return result

        # Still open (PENDING/SUBMITTED/ACCEPTED/OPEN/PARTIALLY_FILLED) —
        # OrderMonitor (not started by this engine — see that class)
        # is what eventually resolves it to a terminal state.
        self._history.append(result)
        logger.info(
            f"OrderExecutionEngine: order in progress | trade_id={trade_id} "
            f"broker_order_id={order.order_id} status={order.status.value}"
        )
        return result

    async def cancel(self, trade_id: str) -> ExecutionResult:
        """
        Marks a still-tracked, non-terminal execution as CANCELLED.

        Honest limitation: IBroker has no cancel_order() method — neither
        PaperBroker nor DhanBroker expose one — and adding one would mean
        changing the shared interface AND both broker implementations,
        a bigger change than this step's "small, well-justified change"
        allowance covers. This can only cancel an order this engine
        itself hasn't yet observed reach a broker-confirmed terminal
        state; it does NOT call any real broker-side cancel API. A caller
        must not assume a resting order still held at the exchange (e.g.
        a LIMIT/STOP_LOSS order Dhan is holding) is actually cancelled
        just because this returns CANCELLED.
        """
        result = self._executions.get(trade_id)
        if result is None:
            raise ValueError(f"No tracked execution for trade_id '{trade_id}'")
        if result.is_terminal:
            raise ValueError(f"Execution for trade_id '{trade_id}' is already terminal ({result.status.value})")

        result.order.status = OrderStatus.CANCELLED
        result.phase = ExecutionPhase.COMPLETED
        result.completed_at = _now()
        result.broker_messages.append(
            "Cancelled locally — IBroker has no cancel_order() API; the broker may still be holding this order."
        )
        self._finish(result, ExecutionEventType.ORDER_CANCELLED)
        logger.warning(f"OrderExecutionEngine: locally cancelled | trade_id={trade_id} (broker-side state not verified)")
        return result

    def mark_timeout(self, trade_id: str) -> ExecutionResult | None:
        """Called by OrderMonitor when execution_timeout_seconds elapses with no terminal status."""
        result = self._executions.get(trade_id)
        if result is None or result.is_terminal:
            return None
        result.order.status = OrderStatus.TIMEOUT
        result.phase = ExecutionPhase.COMPLETED
        result.completed_at = _now()
        self._finish(result, ExecutionEventType.ORDER_TIMEOUT)
        logger.warning(f"OrderExecutionEngine: execution timed out | trade_id={trade_id} broker_order_id={result.broker_order_id}")
        return result

    async def refresh(self, trade_id: str) -> ExecutionResult | None:
        """
        Re-polls the broker for one tracked, non-terminal execution's
        current status — what OrderMonitor calls per tick, and what a
        caller can call directly for an immediate check.
        """
        result = self._executions.get(trade_id)
        if result is None or result.is_terminal:
            return result

        orders = await self._broker.get_orders()
        matched = next((o for o in orders if o.order_id == result.broker_order_id), None)
        if matched is None or matched.status == result.order.status:
            return result

        result.order = matched
        normalized = _normalize(matched.status)

        if normalized in _ACCEPTED_STATUSES and result.accepted_at is None:
            result.accepted_at = _now()
            self._emit(ExecutionEventType.ORDER_ACCEPTED, result)
        elif matched.status == OrderStatus.PARTIALLY_FILLED:
            self._emit(ExecutionEventType.ORDER_PARTIALLY_FILLED, result)
        elif matched.status == OrderStatus.FILLED:
            result.phase = ExecutionPhase.COMPLETED
            result.completed_at = _now()
            await self._notify_trade_management(result)
            self._finish(result, ExecutionEventType.ORDER_FILLED)
        elif matched.status == OrderStatus.CANCELLED:
            result.phase = ExecutionPhase.COMPLETED
            result.completed_at = _now()
            self._finish(result, ExecutionEventType.ORDER_CANCELLED)
        elif matched.status == OrderStatus.REJECTED:
            result.phase = ExecutionPhase.COMPLETED
            result.completed_at = _now()
            self._finish(result, ExecutionEventType.ORDER_REJECTED)

        return result

    async def _submit_with_retry(self, request: OrderRequest) -> tuple[Order | None, int, str | None]:
        last_error: str | None = None
        for attempt in range(self._config.retry_count + 1):
            try:
                order = await self._broker.place_order(request)
                return order, attempt, None
            except Exception as exc:  # noqa: BLE001 — any exception here means "never got an answer from the broker"
                last_error = str(exc)
                logger.error(
                    f"OrderExecutionEngine: place_order raised (attempt {attempt + 1}/{self._config.retry_count + 1}) "
                    f"| symbol={request.symbol} error={exc}"
                )
                if attempt < self._config.retry_count:
                    await asyncio.sleep(self._config.retry_delay_seconds)
        return None, self._config.retry_count, last_error

    def _validate(self, request: OrderRequest) -> str | None:
        if not request.symbol:
            return "Symbol is required"
        if request.quantity <= 0:
            return f"Quantity must be positive, got {request.quantity}"
        if request.order_type in (OrderType.LIMIT, OrderType.STOP_LOSS) and not request.limit_price:
            return f"{request.order_type.value} orders require limit_price"
        if request.order_type in (OrderType.STOP_LOSS, OrderType.STOP_LOSS_MARKET) and not request.trigger_price:
            return f"{request.order_type.value} orders require trigger_price"
        return None

    async def _notify_trade_management(self, result: ExecutionResult) -> None:
        if self._trade_management_engine is None:
            logger.debug("OrderExecutionEngine: no TradeManagementEngine wired — fill not propagated")
            return
        try:
            summary = await self._trade_management_engine.reconcile()
            logger.info(
                f"OrderExecutionEngine: notified Trade Management via reconcile() | "
                f"trade_id={result.trade_id} adopted={summary.adopted}"
            )
        except Exception as exc:
            logger.error(f"OrderExecutionEngine: reconcile() after fill failed | trade_id={result.trade_id} error={exc}")

    def _finish(self, result: ExecutionResult, event_type: ExecutionEventType) -> None:
        if result.trade_id:
            self._executions[result.trade_id] = result
        self._history.append(result)
        self._emit(event_type, result)
        logger.info(
            f"OrderExecutionEngine: execution complete | trade_id={result.trade_id} "
            f"status={result.status.value} broker_order_id={result.broker_order_id}"
        )

    @staticmethod
    def _advance(current: ExecutionPhase, target: ExecutionPhase) -> ExecutionPhase:
        if target not in VALID_PHASE_TRANSITIONS[current]:
            raise ValueError(f"Invalid execution phase transition: {current.value} -> {target.value}")
        return target

    def _emit(self, event_type: ExecutionEventType, result: ExecutionResult) -> None:
        event = ExecutionEvent(
            event_type,
            {
                "trade_id": result.trade_id, "broker_order_id": result.broker_order_id,
                "status": result.status.value, "symbol": result.order.symbol,
            },
        )
        logger.debug(f"OrderExecutionEngine: event {event_type.value} | {event.payload}")
        for callback in self._event_callbacks:
            try:
                callback(event)
            except Exception as exc:
                logger.error(f"OrderExecutionEngine: on_event callback error: {exc}")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _new_trade_id() -> str:
    return f"TID-{uuid.uuid4().hex[:12]}"


def _new_execution_id() -> str:
    return f"EXE-{uuid.uuid4().hex[:12]}"


def _normalize(status: OrderStatus) -> OrderStatus:
    return OrderStatus.ACCEPTED if status == OrderStatus.OPEN else status


def _placeholder_order(request: OrderRequest, status: OrderStatus, reason: str | None) -> Order:
    return Order(
        order_id=f"LOCAL-{uuid.uuid4().hex[:12]}", symbol=request.symbol, side=request.side,
        order_type=request.order_type, quantity=request.quantity, strategy_name=request.strategy_name,
        status=status, created_at=_now(), limit_price=request.limit_price, rejection_reason=reason,
    )
