"""
api/v1/routes/execution.py

Order Execution Engine endpoints.

Prefix: /api/v1/execution (registered in app.py)

Persistence reuses PersistenceService.record_order() — already fully
implemented since Step 14, never previously called by any route — and
AuditService.log_order_modified()/log_order_cancelled() — also already
implemented and already used elsewhere, unchanged. No new persistence
code was needed for this step; see the audit's Missing Components
findings on record_order() being unused dead code before this route
wired it up.
"""

from fastapi import APIRouter, HTTPException

from src.api.dependencies.database import AuditServiceDep, PersistenceServiceDep
from src.api.dependencies.execution import OrderExecutionEngineDep
from src.api.v1.schemas.execution import (
    CancelExecutionRequest,
    ExecuteOrderRequest,
    ExecutionHistoryResponse,
    ExecutionResultResponse,
)
from src.domain.entities.order import OrderRequest

router = APIRouter(prefix="/execution", tags=["Order Execution Engine"])


@router.post("/execute", response_model=ExecutionResultResponse, summary="Submit an approved trade request for execution")
async def execute(
    request: ExecuteOrderRequest,
    engine: OrderExecutionEngineDep,
    persistence: PersistenceServiceDep,
    audit: AuditServiceDep,
) -> ExecutionResultResponse:
    order_request = OrderRequest(
        symbol=request.symbol,
        side=request.side,
        order_type=request.order_type,
        quantity=request.quantity,
        strategy_name=request.strategy_name,
        reference_price=request.reference_price,
        option_type=request.option_type,
        strike_price=request.strike_price,
        expiry=request.expiry,
        limit_price=request.limit_price,
        stop_loss_percent=request.stop_loss_percent,
        target_percent=request.target_percent,
        trailing_stop_percent=request.trailing_stop_percent,
        trade_id=request.trade_id,
        exchange=request.exchange,
        product_type=request.product_type,
        trigger_price=request.trigger_price,
        risk_metadata=request.risk_metadata,
    )
    result = await engine.execute(order_request)

    await persistence.record_order(result.order)
    if not result.is_terminal:
        await audit.log_order_modified(result.broker_order_id, {"status": result.status.value, "phase": result.phase.value})

    return ExecutionResultResponse.from_domain(result)


@router.get("/orders", response_model=ExecutionHistoryResponse, summary="Get every currently tracked execution")
async def get_orders(engine: OrderExecutionEngineDep) -> ExecutionHistoryResponse:
    results = engine.get_all_orders()
    return ExecutionHistoryResponse(count=len(results), history=[ExecutionResultResponse.from_domain(r) for r in results])


@router.get("/history", response_model=ExecutionHistoryResponse, summary="Get recent execution history (terminal and in-progress)")
async def get_history(engine: OrderExecutionEngineDep, limit: int = 20) -> ExecutionHistoryResponse:
    results = engine.get_history(limit)
    return ExecutionHistoryResponse(count=len(results), history=[ExecutionResultResponse.from_domain(r) for r in results])


@router.get("/{trade_id}", response_model=ExecutionResultResponse, summary="Get one execution by trade_id")
async def get_execution(trade_id: str, engine: OrderExecutionEngineDep) -> ExecutionResultResponse:
    result = engine.get_execution(trade_id)
    if result is None:
        raise HTTPException(status_code=404, detail=f"No tracked execution for trade_id '{trade_id}'")
    return ExecutionResultResponse.from_domain(result)


@router.post("/cancel", response_model=ExecutionResultResponse, summary="Cancel a still-tracked, non-terminal execution")
async def cancel(
    request: CancelExecutionRequest,
    engine: OrderExecutionEngineDep,
    persistence: PersistenceServiceDep,
    audit: AuditServiceDep,
) -> ExecutionResultResponse:
    try:
        result = await engine.cancel(request.trade_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    await persistence.record_order(result.order)
    await audit.log_order_cancelled(result.broker_order_id, reason="Cancelled via POST /execution/cancel")
    return ExecutionResultResponse.from_domain(result)
