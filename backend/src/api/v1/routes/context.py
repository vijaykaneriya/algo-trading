"""
api/v1/routes/context.py

Market Context Engine endpoints.

Prefix: /api/v1/context (registered in app.py)

GET /context/current returns null fields inside a 200 (not 404) when no
refresh() has run yet — a fresh process cold-starting has no snapshot,
and that is a normal, well-defined state, not an error (see
MarketContextProvider's docstring).
"""

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from src.api.dependencies.context import ContextConfigDep, MarketContextEngineDep
from src.api.v1.schemas.context import (
    ContextConfigResponse,
    ContextConfigUpdateRequest,
    ContextHistoryResponse,
    ContextRefreshResponse,
    ContextSnapshotResponse,
)
from src.infrastructure.dhan.exceptions import DhanAPIError, DhanNetworkError

router = APIRouter(prefix="/context", tags=["Market Context Engine"])


def _error_response(exc: Exception) -> JSONResponse:
    if isinstance(exc, DhanAPIError):
        return JSONResponse(
            status_code=exc.http_status,
            content={"error": exc.error_message, "errorCode": exc.error_code, "errorType": exc.error_type},
        )
    return JSONResponse(status_code=502, content={"error": str(exc), "errorCode": "NETWORK_ERROR"})


@router.get("/current", summary="Get the current market context snapshot")
async def get_current(engine: MarketContextEngineDep) -> ContextSnapshotResponse | dict:
    snapshot = engine.get_current()
    if snapshot is None:
        return {"snapshot": None}
    return ContextSnapshotResponse.from_domain(snapshot)


@router.get("/history", response_model=ContextHistoryResponse, summary="Get recent context snapshots")
async def get_history(engine: MarketContextEngineDep, limit: int = 20) -> ContextHistoryResponse:
    history = engine.get_history(limit)
    return ContextHistoryResponse(count=len(history), history=[ContextSnapshotResponse.from_domain(s) for s in history])


@router.get("/score", summary="Get the current context score")
async def get_score(engine: MarketContextEngineDep) -> dict:
    snapshot = engine.get_current()
    if snapshot is None:
        return {"score": None}
    return {"value": snapshot.score.value, "label": snapshot.score.label, "status": snapshot.status}


@router.get("/session", summary="Get the current market session and trading window")
async def get_session(engine: MarketContextEngineDep) -> dict:
    snapshot = engine.get_current()
    if snapshot is None:
        return {"session": None, "trading_window": None}
    return {"session": snapshot.session, "trading_window": snapshot.trading_window}


@router.get("/trend", summary="Get the current trend classification")
async def get_trend(engine: MarketContextEngineDep) -> dict:
    snapshot = engine.get_current()
    return {"trend": snapshot.trend if snapshot else None}


@router.get("/volatility", summary="Get the current volatility classification")
async def get_volatility(engine: MarketContextEngineDep) -> dict:
    snapshot = engine.get_current()
    return {"volatility": snapshot.volatility if snapshot else None}


@router.post("/refresh", response_model=ContextRefreshResponse, summary="Force an immediate context refresh")
async def refresh(engine: MarketContextEngineDep) -> ContextRefreshResponse | JSONResponse:
    try:
        snapshot = await engine.refresh(reason="manual")
    except (DhanAPIError, DhanNetworkError) as exc:
        return _error_response(exc)
    return ContextRefreshResponse(
        reason="manual", status=snapshot.status, score=snapshot.score.value, timestamp=snapshot.timestamp
    )


@router.get("/config", response_model=ContextConfigResponse, summary="Get the current context configuration")
async def get_config(config: ContextConfigDep) -> ContextConfigResponse:
    return ContextConfigResponse.from_domain(config)


@router.post(
    "/config",
    response_model=ContextConfigResponse,
    summary="Update the context configuration",
    description="Only the fields you send are changed. Mutates the shared config in place — the next refresh() sees it immediately.",
)
async def update_config(request: ContextConfigUpdateRequest, config: ContextConfigDep) -> ContextConfigResponse:
    updates = request.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(config, field, value)
    return ContextConfigResponse.from_domain(config)
