"""
domain/entities/execution.py

ExecutionResult — the Order Execution Engine's own envelope around one
Order's lifecycle. Deliberately WRAPS Order rather than duplicating its
fields (symbol, side, quantity, filled_price, ...) — "Do not duplicate
request models" applies just as much to the output side. Everything
Order already tracks is read through it (broker_order_id, average_price,
filled_quantity, remaining_quantity are computed properties, not copies);
ExecutionResult only adds what genuinely doesn't belong on Order:
trade_id (the Risk/Decision-layer correlation ID an Order, being pure
IBroker vocabulary, has no reason to know about), the phase timestamps,
retry bookkeeping, and broker/error messages.

ExecutionPhase is a SEPARATE, narrower enum from OrderStatus — the
spec's CREATED -> VALIDATING -> SUBMITTING -> ... state machine describes
phases of the ENGINE'S OWN work before an Order even exists (or while
waiting on one), not states of the order itself. Folding CREATED/
VALIDATING/SUBMITTING into OrderStatus (a shared, persisted, cross-broker
type) would pollute it with internal orchestration detail nothing else
in the codebase needs. OrderStatus (domain/entities/order.py) still
carries the actual, broker-facing terminal states.
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum

from src.domain.entities.order import Order, OrderStatus


class ExecutionPhase(str, Enum):
    CREATED = "CREATED"
    VALIDATING = "VALIDATING"
    SUBMITTING = "SUBMITTING"
    MONITORING = "MONITORING"
    COMPLETED = "COMPLETED"


# Valid phase transitions — enforced by OrderExecutionEngine._advance_phase().
# Any phase may jump straight to COMPLETED (validation failure -> REJECTED,
# submission exception -> FAILED, immediate broker fill -> FILLED all skip
# MONITORING entirely — only an order left in a non-terminal OrderStatus
# after submission actually needs OrderMonitor's attention).
VALID_PHASE_TRANSITIONS: dict[ExecutionPhase, frozenset[ExecutionPhase]] = {
    ExecutionPhase.CREATED: frozenset({ExecutionPhase.VALIDATING}),
    ExecutionPhase.VALIDATING: frozenset({ExecutionPhase.SUBMITTING, ExecutionPhase.COMPLETED}),
    ExecutionPhase.SUBMITTING: frozenset({ExecutionPhase.MONITORING, ExecutionPhase.COMPLETED}),
    ExecutionPhase.MONITORING: frozenset({ExecutionPhase.COMPLETED}),
    ExecutionPhase.COMPLETED: frozenset(),
}

TERMINAL_ORDER_STATUSES = frozenset(
    {OrderStatus.FILLED, OrderStatus.CANCELLED, OrderStatus.REJECTED, OrderStatus.FAILED, OrderStatus.TIMEOUT}
)


@dataclass(slots=True)
class ExecutionResult:
    """One trade request's execution lifecycle, from CREATED through to a terminal OrderStatus."""

    execution_id: str
    trade_id: str | None
    order: Order
    phase: ExecutionPhase
    submitted_at: datetime | None = None
    accepted_at: datetime | None = None
    completed_at: datetime | None = None
    retry_count: int = 0
    broker_messages: list[str] = field(default_factory=list)
    error_message: str | None = None

    @property
    def status(self) -> OrderStatus:
        return self.order.status

    @property
    def broker_order_id(self) -> str:
        return self.order.order_id

    @property
    def average_price(self) -> float | None:
        return self.order.filled_price

    @property
    def filled_quantity(self) -> int:
        return self.order.filled_quantity or 0

    @property
    def remaining_quantity(self) -> int:
        return max(0, self.order.quantity - self.filled_quantity)

    @property
    def is_terminal(self) -> bool:
        return self.order.status in TERMINAL_ORDER_STATUSES
