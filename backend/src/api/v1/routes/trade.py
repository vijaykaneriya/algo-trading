"""
api/v1/routes/trade.py

Trade Management Engine endpoints.

Prefix: /api/v1/trade (registered in app.py)

exit_trade/squareoff_all/emergency_exit no longer persist the completed
ManagedTrade themselves — PersistenceService.record_managed_trade() (for
GET /trades/history) is now called exactly once, uniformly, from the
TRADE_CLOSED event hook in api/dependencies/trade.py, the same signal
every closing path (these routes, monitor_tick(), and reconcile()) emits.

Step 13 enhancement additions — update-stoploss, update-target,
emergency-exit, archive. Each follows the exact same
try/ValueError-to-400 shape as the existing exit endpoint, and each
writes an audit log entry the same way exit_trade/squareoff_all already
persist — no new error-handling pattern introduced.
"""

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from src.api.dependencies.database import AuditServiceDep
from src.api.dependencies.trade import TradeManagementEngineDep, build_stop_loss_strategy, build_target_strategy
from src.api.v1.schemas.trade import (
    ArchiveRequest,
    ArchiveResponse,
    EmergencyExitRequest,
    ExitTradeRequest,
    ManagedTradeResponse,
    ReconcileResponse,
    TradeStatisticsResponse,
    UpdateStopLossRequest,
    UpdateTargetRequest,
)

router = APIRouter(prefix="/trade", tags=["Trade Management Engine"])


@router.get("/open", response_model=list[ManagedTradeResponse], summary="Get all actively managed trades")
async def get_open_trades(engine: TradeManagementEngineDep) -> list[ManagedTradeResponse]:
    return [ManagedTradeResponse.from_domain(t) for t in engine.get_open_trades()]


@router.get("/history", response_model=list[ManagedTradeResponse], summary="Get the trade journal (completed trades)")
async def get_trade_history(engine: TradeManagementEngineDep) -> list[ManagedTradeResponse]:
    return [ManagedTradeResponse.from_domain(t) for t in engine.get_trade_history()]


@router.get("/statistics", response_model=TradeStatisticsResponse, summary="Get aggregate trade statistics")
async def get_statistics(engine: TradeManagementEngineDep) -> TradeStatisticsResponse:
    return TradeStatisticsResponse.from_domain(engine.get_statistics())


@router.get("/{trade_id}", response_model=ManagedTradeResponse, summary="Get one managed trade by ID")
async def get_trade(trade_id: str, engine: TradeManagementEngineDep) -> ManagedTradeResponse | JSONResponse:
    trade = engine.get_trade(trade_id)
    if trade is None:
        return JSONResponse(status_code=404, content={"error": f"No trade with id '{trade_id}'"})
    return ManagedTradeResponse.from_domain(trade)


@router.post(
    "/exit",
    response_model=ManagedTradeResponse,
    summary="Manually exit a trade (fully, or partially if quantity is given)",
)
async def exit_trade(
    request: ExitTradeRequest, engine: TradeManagementEngineDep
) -> ManagedTradeResponse | JSONResponse:
    try:
        trade = await engine.exit_trade(request.trade_id, request.quantity)
    except ValueError as exc:
        return JSONResponse(status_code=400, content={"error": str(exc)})
    return ManagedTradeResponse.from_domain(trade)


@router.post("/squareoff-all", response_model=list[ManagedTradeResponse], summary="Force-exit every actively managed trade")
async def squareoff_all(engine: TradeManagementEngineDep) -> list[ManagedTradeResponse]:
    trades = await engine.squareoff_all()
    return [ManagedTradeResponse.from_domain(t) for t in trades]


@router.post(
    "/reconcile",
    response_model=ReconcileResponse,
    summary="Sync with the broker now: adopt new/recovered positions, detect externally-closed trades and discrepancies",
)
async def reconcile(engine: TradeManagementEngineDep) -> ReconcileResponse:
    summary = await engine.reconcile()
    return ReconcileResponse.from_domain(summary)


@router.post(
    "/update-stoploss",
    response_model=ManagedTradeResponse,
    summary="Manually recompute or set a trade's stop-loss (FIXED/TRAILING/BREAKEVEN strategy, or an absolute price)",
)
async def update_stop_loss(
    request: UpdateStopLossRequest, engine: TradeManagementEngineDep, audit: AuditServiceDep
) -> ManagedTradeResponse | JSONResponse:
    try:
        strategy = build_stop_loss_strategy(request.strategy) if request.strategy else None
        trade = await engine.update_stop_loss(request.trade_id, strategy=strategy, absolute_price=request.absolute_price)
    except ValueError as exc:
        return JSONResponse(status_code=400, content={"error": str(exc)})
    await audit.log_trade_lifecycle_event(trade.trade_id, "STOP_LOSS_UPDATED", {"new_stop_loss_price": trade.stop_loss_price})
    return ManagedTradeResponse.from_domain(trade)


@router.post(
    "/update-target",
    response_model=ManagedTradeResponse,
    summary="Manually recompute or set a trade's target (SINGLE/MULTIPLE/RISK_REWARD/TIME_BASED strategy, or an absolute price)",
)
async def update_target(
    request: UpdateTargetRequest, engine: TradeManagementEngineDep, audit: AuditServiceDep
) -> ManagedTradeResponse | JSONResponse:
    try:
        strategy = build_target_strategy(request.strategy) if request.strategy else None
        trade = await engine.update_target(request.trade_id, strategy=strategy, absolute_price=request.absolute_price)
    except ValueError as exc:
        return JSONResponse(status_code=400, content={"error": str(exc)})
    await audit.log_trade_lifecycle_event(trade.trade_id, "TARGET_UPDATED", {"new_target_price": trade.target_price})
    return ManagedTradeResponse.from_domain(trade)


@router.post(
    "/emergency-exit",
    response_model=ManagedTradeResponse,
    summary="Force-close a trade locally even if the broker call fails — for broker disconnect/unexpected-response scenarios",
)
async def emergency_exit(
    request: EmergencyExitRequest, engine: TradeManagementEngineDep, audit: AuditServiceDep
) -> ManagedTradeResponse | JSONResponse:
    try:
        trade = await engine.emergency_exit(request.trade_id)
    except ValueError as exc:
        return JSONResponse(status_code=400, content={"error": str(exc)})
    await audit.log_trade_lifecycle_event(trade.trade_id, "EMERGENCY_EXIT", {"symbol": trade.symbol, "pnl": trade.total_pnl})
    return ManagedTradeResponse.from_domain(trade)


@router.post(
    "/archive",
    response_model=ArchiveResponse,
    summary="Move terminal trades older than archive_after_seconds out of the hot in-memory dict",
)
async def archive_trades(request: ArchiveRequest, engine: TradeManagementEngineDep) -> ArchiveResponse:
    archived = engine.archive_completed_trades(request.older_than_seconds)
    return ArchiveResponse(archived_trade_ids=[t.trade_id for t in archived], count=len(archived))
