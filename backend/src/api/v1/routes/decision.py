"""
api/v1/routes/decision.py

Decision Engine endpoints.

Prefix: /api/v1/decision (registered in app.py)

POST /decision/evaluate is the only trigger for this engine — no
background monitor (see DecisionEngine's docstring for why). The caller
supplies the Strategy Signal in the request body (SignalEngine has no
persisted "current signal" to pull from); everything else (scanner
candidate, market context, position/orders/wallet) is gathered
internally from already-running singletons.
"""

from datetime import datetime, timezone

from fastapi import APIRouter

from src.api.dependencies.database import PersistenceServiceDep
from src.api.dependencies.decision import DecisionConfigDep, DecisionEngineDep
from src.api.v1.schemas.decision import (
    DecisionConfigResponse,
    DecisionConfigUpdateRequest,
    DecisionEvaluateRequest,
    DecisionHistoryResponse,
    DecisionResultResponse,
)
from src.domain.entities.decision import DecisionRequest

router = APIRouter(prefix="/decision", tags=["Decision Engine"])


@router.get("/current", summary="Get the most recent decision")
async def get_current(engine: DecisionEngineDep) -> DecisionResultResponse | dict:
    result = engine.get_current()
    if result is None:
        return {"decision": None}
    return DecisionResultResponse.from_domain(result)


@router.get("/history", response_model=DecisionHistoryResponse, summary="Get recent decision history")
async def get_history(engine: DecisionEngineDep, limit: int = 20) -> DecisionHistoryResponse:
    history = engine.get_history(limit)
    return DecisionHistoryResponse(count=len(history), history=[DecisionResultResponse.from_domain(r) for r in history])


@router.get("/config", response_model=DecisionConfigResponse, summary="Get the current decision configuration")
async def get_config(config: DecisionConfigDep) -> DecisionConfigResponse:
    return DecisionConfigResponse.from_domain(config)


@router.post(
    "/config",
    response_model=DecisionConfigResponse,
    summary="Update the decision configuration",
    description="Only the fields you send are changed. Mutates the shared config in place — the next evaluate() sees it immediately.",
)
async def update_config(request: DecisionConfigUpdateRequest, config: DecisionConfigDep) -> DecisionConfigResponse:
    updates = request.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(config, field, value)
    return DecisionConfigResponse.from_domain(config)


@router.post(
    "/evaluate",
    response_model=DecisionResultResponse,
    summary="Evaluate a strategy signal and decide APPROVED / REJECTED / WAIT / HOLD",
)
async def evaluate(request: DecisionEvaluateRequest, engine: DecisionEngineDep, persistence: PersistenceServiceDep) -> DecisionResultResponse:
    decision_request = DecisionRequest(
        strategy_name=request.strategy_name,
        underlying=request.underlying,
        symbol=request.symbol,
        signal_type=request.signal_type,
        signal_timestamp=request.signal_timestamp,
        requested_at=datetime.now(timezone.utc),
        reasons=request.reasons,
        strategy_confidence=request.strategy_confidence,
    )
    result = await engine.evaluate(decision_request)
    await persistence.record_decision(decision_request, result)
    return DecisionResultResponse.from_domain(result)
