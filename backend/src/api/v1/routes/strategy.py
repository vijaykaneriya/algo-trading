"""
api/v1/routes/strategy.py

Strategy Management endpoints.

Prefix: /api/v1/strategies (registered in app.py)

Every handler depends on StrategyRegistryServiceDep only — never a
repository, never StrategyManager directly. Enable/disable/pause/resume
and config updates broadcast a `category: "strategy"` WebSocket event
(topic "strategy") on success, through the same RealtimeConnectionManager
every other real-time source uses (see api/dependencies/market_data.py's
tick broadcast for the identical pattern) — this is what lets the
Angular RealtimeService's `on('strategy')` stream reflect changes made
from another session/tab without a manual refresh.

No signal generation, indicator math, or decision logic lives here —
strictly presenting/configuring/monitoring what StrategyRegistryService
computes.
"""

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from src.api.dependencies.strategy import StrategyRegistryServiceDep
from src.api.realtime.connection_manager import get_connection_manager
from src.api.v1.schemas.strategy import (
    StrategyConfigResponse,
    StrategyConfigUpdateRequest,
    StrategyListResponse,
    StrategyResponse,
    StrategySignalResponse,
    StrategyStatisticsResponse,
)
from src.services.strategy_registry_service import StrategyActionError, StrategyConfigError

router = APIRouter(prefix="/strategies", tags=["Strategy Management"])


async def _broadcast(event_type: str, payload: dict) -> None:
    await get_connection_manager().broadcast("strategy", {"category": "strategy", "type": event_type, "payload": payload})


@router.get("", response_model=StrategyListResponse, summary="List every registered strategy")
async def list_strategies(registry: StrategyRegistryServiceDep) -> StrategyListResponse:
    views = await registry.list_strategies()
    strategies = [StrategyResponse.from_domain(v) for v in views]
    return StrategyListResponse(count=len(strategies), strategies=strategies)


@router.get(
    "/signals/recent",
    response_model=list[StrategySignalResponse],
    summary="Get the most recent signals across every strategy",
)
async def get_recent_signals_all(registry: StrategyRegistryServiceDep, limit: int = 50) -> list[StrategySignalResponse]:
    rows = await registry.get_all_recent_signals(limit=limit)
    return [StrategySignalResponse.from_model(row) for row in rows]


@router.get("/{name}", response_model=StrategyResponse, summary="Get one strategy's detail")
async def get_strategy(name: str, registry: StrategyRegistryServiceDep) -> StrategyResponse | JSONResponse:
    view = await registry.get_strategy(name)
    if view is None:
        return JSONResponse(status_code=404, content={"error": f"Strategy '{name}' not found"})
    return StrategyResponse.from_domain(view)


@router.get("/{name}/config", response_model=StrategyConfigResponse, summary="Get one strategy's configuration")
async def get_strategy_config(name: str, registry: StrategyRegistryServiceDep) -> StrategyConfigResponse | JSONResponse:
    view = await registry.get_strategy(name)
    if view is None:
        return JSONResponse(status_code=404, content={"error": f"Strategy '{name}' not found"})
    return StrategyConfigResponse(**view.config.to_dict())


@router.patch(
    "/{name}/config",
    response_model=StrategyConfigResponse,
    summary="Update one strategy's configuration",
    description="Only the fields you send are changed. Validated server-side (priority/max_positions/max_trades_per_day/cooldown_seconds ranges) — the frontend never validates or computes these.",
)
async def update_strategy_config(
    name: str, request: StrategyConfigUpdateRequest, registry: StrategyRegistryServiceDep
) -> StrategyConfigResponse | JSONResponse:
    try:
        view = await registry.update_config(name, request.model_dump(exclude_unset=True))
    except KeyError:
        return JSONResponse(status_code=404, content={"error": f"Strategy '{name}' not found"})
    except StrategyConfigError as exc:
        return JSONResponse(status_code=400, content={"error": str(exc)})
    response = StrategyConfigResponse(**view.config.to_dict())
    await _broadcast("config_updated", {"name": name, "config": response.model_dump()})
    return response


async def _apply_action(name: str, registry: StrategyRegistryServiceDep, action: str) -> StrategyResponse | JSONResponse:
    method = getattr(registry, action)
    try:
        view = await method(name)
    except KeyError:
        return JSONResponse(status_code=404, content={"error": f"Strategy '{name}' not found"})
    except StrategyActionError as exc:
        return JSONResponse(status_code=400, content={"error": str(exc)})
    response = StrategyResponse.from_domain(view)
    await _broadcast("status_changed", response.model_dump(mode="json"))
    return response


@router.post("/{name}/enable", response_model=StrategyResponse, summary="Enable a strategy (moves it to RUNNING)")
async def enable_strategy(name: str, registry: StrategyRegistryServiceDep) -> StrategyResponse | JSONResponse:
    return await _apply_action(name, registry, "enable")


@router.post("/{name}/disable", response_model=StrategyResponse, summary="Disable a strategy")
async def disable_strategy(name: str, registry: StrategyRegistryServiceDep) -> StrategyResponse | JSONResponse:
    return await _apply_action(name, registry, "disable")


@router.post("/{name}/pause", response_model=StrategyResponse, summary="Pause a running strategy")
async def pause_strategy(name: str, registry: StrategyRegistryServiceDep) -> StrategyResponse | JSONResponse:
    # Calls pause_deployment(), not the plain pause() this route called
    # before the Strategy Builder Framework (Step S1) — it does the exact
    # same StrategyStatus RUNNING->PAUSED transition (raises the same
    # KeyError/StrategyActionError _apply_action already handles) and
    # additionally keeps builder_status in sync for a builder-authored,
    # deployed strategy. A no-op for any non-builder row (builder_status
    # only ever leaves "DRAFT" via a builder action), so this route's
    # response is byte-for-byte unchanged for every existing caller.
    return await _apply_action(name, registry, "pause_deployment")


@router.post("/{name}/resume", response_model=StrategyResponse, summary="Resume a paused strategy")
async def resume_strategy(name: str, registry: StrategyRegistryServiceDep) -> StrategyResponse | JSONResponse:
    return await _apply_action(name, registry, "resume_deployment")


@router.get(
    "/{name}/statistics",
    response_model=StrategyStatisticsResponse,
    summary="Get one strategy's performance statistics",
)
async def get_strategy_statistics(name: str, registry: StrategyRegistryServiceDep) -> StrategyStatisticsResponse:
    stats = await registry.get_statistics(name)
    return StrategyStatisticsResponse.from_domain(stats)


@router.get(
    "/{name}/signals",
    response_model=list[StrategySignalResponse],
    summary="Get one strategy's recent signals",
)
async def get_strategy_signals(name: str, registry: StrategyRegistryServiceDep, limit: int = 50) -> list[StrategySignalResponse]:
    rows = await registry.get_recent_signals(name, limit=limit)
    return [StrategySignalResponse.from_model(row) for row in rows]
