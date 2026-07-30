"""
api/v1/schemas/execution.py

Pydantic v2 schemas for the Order Execution Engine API.
"""

from datetime import datetime

from pydantic import BaseModel

from src.domain.entities.execution import ExecutionPhase, ExecutionResult
from src.domain.entities.order import OptionType, OrderSide, OrderStatus, OrderType


class ExecuteOrderRequest(BaseModel):
    """
    Mirrors OrderRequest's fields directly (no duplicate model — see this
    step's own "Do not duplicate request models" instruction); this is
    just the HTTP-facing shape Pydantic needs to validate a JSON body.
    """

    trade_id: str | None = None
    symbol: str
    side: OrderSide
    order_type: OrderType
    quantity: int
    strategy_name: str
    reference_price: float
    option_type: OptionType | None = None
    strike_price: float | None = None
    expiry: str | None = None
    limit_price: float | None = None
    trigger_price: float | None = None
    stop_loss_percent: float | None = None
    target_percent: float | None = None
    trailing_stop_percent: float | None = None
    exchange: str | None = None
    product_type: str | None = None
    risk_metadata: dict = {}


class ExecutionResultResponse(BaseModel):
    execution_id: str
    trade_id: str | None
    broker_order_id: str
    symbol: str
    side: OrderSide
    order_type: OrderType
    quantity: int
    status: OrderStatus
    phase: ExecutionPhase
    average_price: float | None
    filled_quantity: int
    remaining_quantity: int
    submitted_at: datetime | None
    accepted_at: datetime | None
    completed_at: datetime | None
    retry_count: int
    broker_messages: list[str]
    error_message: str | None
    rejection_reason: str | None

    @classmethod
    def from_domain(cls, result: ExecutionResult) -> "ExecutionResultResponse":
        return cls(
            execution_id=result.execution_id,
            trade_id=result.trade_id,
            broker_order_id=result.broker_order_id,
            symbol=result.order.symbol,
            side=result.order.side,
            order_type=result.order.order_type,
            quantity=result.order.quantity,
            status=result.status,
            phase=result.phase,
            average_price=result.average_price,
            filled_quantity=result.filled_quantity,
            remaining_quantity=result.remaining_quantity,
            submitted_at=result.submitted_at,
            accepted_at=result.accepted_at,
            completed_at=result.completed_at,
            retry_count=result.retry_count,
            broker_messages=result.broker_messages,
            error_message=result.error_message,
            rejection_reason=result.order.rejection_reason,
        )


class ExecutionHistoryResponse(BaseModel):
    count: int
    history: list[ExecutionResultResponse]


class CancelExecutionRequest(BaseModel):
    trade_id: str
