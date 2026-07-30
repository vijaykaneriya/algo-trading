"""
api/v1/routes/orchestrator.py

Trading Orchestrator endpoints.

Prefix: /api/v1/orchestrator (registered in app.py)

Every handler here calls exactly one TradingOrchestrator method — no
business logic, matching the orchestrator's own "coordinator only" rule.
"""

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from src.api.dependencies.orchestrator import TradingOrchestratorDep
from src.api.v1.schemas.orchestrator import (
    HealthResponse,
    MetricsResponse,
    OrchestratorStatusResponse,
    RecoverResponse,
    SessionResponse,
)

router = APIRouter(prefix="/orchestrator", tags=["Trading Orchestrator"])


@router.post("/start", response_model=OrchestratorStatusResponse, summary="Run the full startup sequence")
async def start(orchestrator: TradingOrchestratorDep) -> OrchestratorStatusResponse:
    await orchestrator.start()
    return OrchestratorStatusResponse(
        state=orchestrator.state, session_state=orchestrator.session_state, trading_enabled=orchestrator.trading_enabled
    )


@router.post("/stop", response_model=OrchestratorStatusResponse, summary="Run the full graceful shutdown sequence")
async def stop(orchestrator: TradingOrchestratorDep) -> OrchestratorStatusResponse:
    await orchestrator.stop()
    return OrchestratorStatusResponse(
        state=orchestrator.state, session_state=orchestrator.session_state, trading_enabled=orchestrator.trading_enabled
    )


@router.post("/pause", response_model=OrchestratorStatusResponse, summary="Pause new trading without stopping monitors")
async def pause(orchestrator: TradingOrchestratorDep) -> OrchestratorStatusResponse | JSONResponse:
    try:
        await orchestrator.pause()
    except ValueError as exc:
        return JSONResponse(status_code=400, content={"error": str(exc)})
    return OrchestratorStatusResponse(
        state=orchestrator.state, session_state=orchestrator.session_state, trading_enabled=orchestrator.trading_enabled
    )


@router.post("/resume", response_model=OrchestratorStatusResponse, summary="Resume trading after a pause")
async def resume(orchestrator: TradingOrchestratorDep) -> OrchestratorStatusResponse | JSONResponse:
    try:
        await orchestrator.resume()
    except ValueError as exc:
        return JSONResponse(status_code=400, content={"error": str(exc)})
    return OrchestratorStatusResponse(
        state=orchestrator.state, session_state=orchestrator.session_state, trading_enabled=orchestrator.trading_enabled
    )


@router.post("/recover", response_model=RecoverResponse, summary="Manually re-run recovery now (does not change orchestrator state)")
async def recover(orchestrator: TradingOrchestratorDep) -> RecoverResponse:
    summary = await orchestrator.recover_now()
    return RecoverResponse(**summary)


@router.get("/status", response_model=OrchestratorStatusResponse, summary="Get the orchestrator's current lifecycle state")
async def status(orchestrator: TradingOrchestratorDep) -> OrchestratorStatusResponse:
    return OrchestratorStatusResponse(
        state=orchestrator.state, session_state=orchestrator.session_state, trading_enabled=orchestrator.trading_enabled
    )


@router.get("/health", response_model=HealthResponse, summary="Aggregated health: broker, market data, database, monitors")
async def health(orchestrator: TradingOrchestratorDep) -> HealthResponse:
    report = await orchestrator.get_health()
    return HealthResponse.from_domain(report)


@router.get("/session", response_model=SessionResponse, summary="Current trading session workflow state")
async def session(orchestrator: TradingOrchestratorDep) -> SessionResponse:
    state = orchestrator.session_state
    return SessionResponse(session_state=state, allows_new_entries=state.allows_new_entries if state else False)


@router.get("/metrics", response_model=MetricsResponse, summary="Orchestration metrics")
async def metrics(orchestrator: TradingOrchestratorDep) -> MetricsResponse:
    return MetricsResponse(**orchestrator.get_metrics())
