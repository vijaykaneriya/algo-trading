"""
api/v1/routes/strategy_builder.py

Strategy Builder Framework (Step S1) endpoints — create/edit/validate/
version/publish/deploy/archive/delete a strategy authored as a composed
set of rule blocks, without writing a Python class.

Same `/strategies` prefix as api/v1/routes/strategy.py's router, merged
alongside it in app.py rather than folded into that file — authoring
concerns (this file) stay visually separate from monitoring concerns
(strategy.py), while sharing the URL namespace. Every handler depends on
StrategyRegistryServiceDep (extended in place, not duplicated) + on
AuditServiceDep for the one thing this router adds beyond that service:
pairing each mutating call with an audit log entry, the same
route-orchestrates-persistence-and-audit-together pattern
api/v1/routes/execution.py already established.

No signal generation, indicator math, rule interpretation, or trading
side effects happen here — see StrategyRegistryService's own docstring
for the reconciliation it performs; this router only ever calls it.
"""

from fastapi import APIRouter, status
from fastapi.responses import JSONResponse

from src.api.dependencies.auth import CurrentUserDep
from src.api.dependencies.database import AuditServiceDep
from src.api.dependencies.strategy import StrategyRegistryServiceDep
from src.api.v1.schemas.strategy import StrategyResponse
from src.core.config import get_settings
from src.api.v1.schemas.strategy_builder import (
    StrategyCloneRequest,
    StrategyCreateRequest,
    StrategyDefinitionUpdateRequest,
    StrategyValidationResponse,
    StrategyVersionCreateRequest,
    StrategyVersionResponse,
)
from src.services.strategy_registry_service import StrategyActionError, StrategyBuilderError

router = APIRouter(prefix="/strategies", tags=["Strategy Builder"])
_settings = get_settings()


def _not_found(name: str) -> JSONResponse:
    return JSONResponse(status_code=404, content={"error": f"Strategy '{name}' not found"})


@router.post("", response_model=StrategyResponse, status_code=status.HTTP_201_CREATED, summary="Create a new builder-authored strategy")
async def create_strategy(
    request: StrategyCreateRequest, registry: StrategyRegistryServiceDep, audit: AuditServiceDep, current_user: CurrentUserDep
) -> StrategyResponse | JSONResponse:
    try:
        view = await registry.create_strategy(
            request.name, description=request.description, category=request.category, definition=request.definition.model_dump()
        )
    except StrategyBuilderError as exc:
        return JSONResponse(status_code=400, content={"error": str(exc)})
    await audit.log_strategy_event(request.name, "CREATED", {"category": request.category}, actor=current_user.username)
    return StrategyResponse.from_domain(view)


@router.get("/{name}/definition", response_model=StrategyResponse, summary="Get one strategy's full builder definition")
async def get_definition(name: str, registry: StrategyRegistryServiceDep) -> StrategyResponse | JSONResponse:
    view = await registry.get_strategy(name)
    if view is None:
        return _not_found(name)
    return StrategyResponse.from_domain(view)


@router.put("/{name}/definition", response_model=StrategyResponse, summary="Save a strategy's rule definition (Save Draft)")
async def update_definition(
    name: str, request: StrategyDefinitionUpdateRequest, registry: StrategyRegistryServiceDep, audit: AuditServiceDep, current_user: CurrentUserDep
) -> StrategyResponse | JSONResponse:
    try:
        view = await registry.update_definition(name, request.definition.model_dump())
    except KeyError:
        return _not_found(name)
    await audit.log_strategy_event(name, "DEFINITION_SAVED", {}, actor=current_user.username)
    return StrategyResponse.from_domain(view)


@router.post("/{name}/validate", response_model=StrategyValidationResponse, summary="Run structural validation against the current definition")
async def validate_strategy(name: str, registry: StrategyRegistryServiceDep, audit: AuditServiceDep, current_user: CurrentUserDep) -> StrategyValidationResponse | JSONResponse:
    try:
        result = await registry.validate(name)
    except KeyError:
        return _not_found(name)
    await audit.log_strategy_event(
        name, "VALIDATED", {"valid": result.valid, "error_count": len(result.errors)}, actor=current_user.username
    )
    return StrategyValidationResponse.from_domain(result)


@router.post("/{name}/mark-ready", response_model=StrategyResponse, summary="Manually confirm a validated strategy is Ready")
async def mark_ready(name: str, registry: StrategyRegistryServiceDep, audit: AuditServiceDep, current_user: CurrentUserDep) -> StrategyResponse | JSONResponse:
    try:
        view = await registry.mark_ready(name)
    except KeyError:
        return _not_found(name)
    except StrategyBuilderError as exc:
        return JSONResponse(status_code=400, content={"error": str(exc)})
    await audit.log_strategy_event(name, "MARKED_READY", {}, actor=current_user.username)
    return StrategyResponse.from_domain(view)


@router.post("/{name}/publish", response_model=StrategyResponse, summary="Publish a version (creates a version snapshot)")
async def publish_strategy(
    name: str,
    request: StrategyVersionCreateRequest,
    registry: StrategyRegistryServiceDep,
    audit: AuditServiceDep,
    current_user: CurrentUserDep,
) -> StrategyResponse | JSONResponse:
    try:
        view = await registry.publish(name, change_note=request.change_note, created_by=current_user.username)
    except KeyError:
        return _not_found(name)
    except StrategyBuilderError as exc:
        return JSONResponse(status_code=400, content={"error": str(exc)})
    await audit.log_strategy_event(name, "PUBLISHED", {"version": view.version}, actor=current_user.username)
    return StrategyResponse.from_domain(view)


@router.post(
    "/{name}/deploy",
    response_model=StrategyResponse,
    summary="Deploy to Paper — sets a real status and registers into the Live Strategy Runtime",
    description=(
        "Reuses the existing enable() action, so the same real Paper-mode "
        "engine gates apply. Also attempts registration into the Live "
        "Strategy Runtime (a BuilderStrategyEvaluator built from this "
        "strategy's rules) — this only succeeds if `market_selection.symbol` "
        "is set; check `is_registered` on the response to see whether it "
        "actually did. Once registered, real completed candles for that "
        "symbol reach it and any BUY_CALL/BUY_PUT signal flows through the "
        "existing Decision -> Risk -> Execution chain exactly like any other "
        "strategy's — but only once the live market-data pipeline is "
        "actually running (MarketDataService connected, the orchestrator "
        "started with auto_wire_market_data)."
    ),
)
async def deploy_strategy(name: str, registry: StrategyRegistryServiceDep, audit: AuditServiceDep, current_user: CurrentUserDep) -> StrategyResponse | JSONResponse:
    try:
        view = await registry.deploy(name)
    except KeyError:
        return _not_found(name)
    except (StrategyBuilderError, StrategyActionError) as exc:
        return JSONResponse(status_code=400, content={"error": str(exc)})
    await audit.log_strategy_event(name, "DEPLOYED", {"is_registered": view.is_registered}, actor=current_user.username)
    return StrategyResponse.from_domain(view)


@router.post(
    "/{name}/go-live",
    response_model=StrategyResponse,
    summary="Mark a strategy live-approved (PUBLISHED/PAPER_TRADING -> LIVE_TRADING) and register into the runtime",
    description=(
        "Marks this strategy live-approved in the database AND attempts the "
        "same Live Strategy Runtime registration deploy() does (same "
        "`market_selection.symbol` requirement — check `is_registered`). "
        "This does NOT by itself cause LIVE (real-money) orders: whether a "
        "generated signal ever reaches a live order still depends entirely "
        "on the single, existing, app-wide TRADING_MODE setting (see "
        "Settings.trading_mode; check GET /broker/status for its current "
        "value) — this endpoint never changes that switch. With "
        "TRADING_MODE=PAPER (the default), a live-approved, registered "
        "strategy still only ever produces paper trades, same as one only "
        "deployed to paper."
    ),
)
async def go_live_strategy(name: str, registry: StrategyRegistryServiceDep, audit: AuditServiceDep, current_user: CurrentUserDep) -> StrategyResponse | JSONResponse:
    try:
        view = await registry.go_live(name)
    except KeyError:
        return _not_found(name)
    except StrategyBuilderError as exc:
        return JSONResponse(status_code=400, content={"error": str(exc)})
    await audit.log_strategy_event(
        name,
        "LIVE_ENABLED",
        {"is_registered": view.is_registered, "app_trading_mode": _settings.trading_mode},
        actor=current_user.username,
    )
    return StrategyResponse.from_domain(view)


@router.post("/{name}/archive", response_model=StrategyResponse, summary="Archive a strategy (also disables it if currently running/paused)")
async def archive_strategy(name: str, registry: StrategyRegistryServiceDep, audit: AuditServiceDep, current_user: CurrentUserDep) -> StrategyResponse | JSONResponse:
    try:
        view = await registry.archive(name)
    except KeyError:
        return _not_found(name)
    await audit.log_strategy_event(name, "ARCHIVED", {}, actor=current_user.username)
    return StrategyResponse.from_domain(view)


@router.post("/{name}/clone", response_model=StrategyResponse, status_code=status.HTTP_201_CREATED, summary="Clone a strategy into a new draft")
async def clone_strategy(
    name: str, request: StrategyCloneRequest, registry: StrategyRegistryServiceDep, audit: AuditServiceDep, current_user: CurrentUserDep
) -> StrategyResponse | JSONResponse:
    try:
        view = await registry.clone(name, request.new_name)
    except KeyError:
        return _not_found(name)
    except StrategyBuilderError as exc:
        return JSONResponse(status_code=400, content={"error": str(exc)})
    await audit.log_strategy_event(request.new_name, "CREATED", {"cloned_from": name}, actor=current_user.username)
    return StrategyResponse.from_domain(view)


@router.delete("/{name}", response_model=None, summary="Soft-delete a builder-authored strategy")
async def delete_strategy(name: str, registry: StrategyRegistryServiceDep, audit: AuditServiceDep, current_user: CurrentUserDep) -> JSONResponse:
    try:
        await registry.delete(name)
    except KeyError:
        return _not_found(name)
    except StrategyBuilderError as exc:
        return JSONResponse(status_code=400, content={"error": str(exc)})
    await audit.log_strategy_event(name, "DELETED", {}, actor=current_user.username)
    return JSONResponse(status_code=200, content={"deleted": True, "name": name})


@router.get("/{name}/versions", response_model=list[StrategyVersionResponse], summary="List a strategy's version history")
async def list_versions(name: str, registry: StrategyRegistryServiceDep) -> list[StrategyVersionResponse] | JSONResponse:
    try:
        views = await registry.list_versions(name)
    except KeyError:
        return _not_found(name)
    return [StrategyVersionResponse.from_domain(v) for v in views]


@router.post("/{name}/versions", response_model=StrategyVersionResponse, status_code=status.HTTP_201_CREATED, summary="Create a version snapshot without publishing")
async def create_version(
    name: str,
    request: StrategyVersionCreateRequest,
    registry: StrategyRegistryServiceDep,
    audit: AuditServiceDep,
    current_user: CurrentUserDep,
) -> StrategyVersionResponse | JSONResponse:
    try:
        view = await registry.create_version(name, change_note=request.change_note, created_by=current_user.username)
    except KeyError:
        return _not_found(name)
    await audit.log_strategy_event(name, "VERSION_CREATED", {"version": view.version}, actor=current_user.username)
    return StrategyVersionResponse.from_domain(view)


@router.get("/{name}/versions/{version}", response_model=StrategyVersionResponse, summary="Get one version's snapshot")
async def get_version(name: str, version: str, registry: StrategyRegistryServiceDep) -> StrategyVersionResponse | JSONResponse:
    try:
        view = await registry.get_version(name, version)
    except KeyError:
        return _not_found(name)
    if view is None:
        return JSONResponse(status_code=404, content={"error": f"Version '{version}' not found for strategy '{name}'"})
    return StrategyVersionResponse.from_domain(view)


@router.post("/{name}/versions/{version}/restore", response_model=StrategyResponse, summary="Restore a version's definition as a new Draft")
async def restore_version(
    name: str, version: str, registry: StrategyRegistryServiceDep, audit: AuditServiceDep, current_user: CurrentUserDep
) -> StrategyResponse | JSONResponse:
    try:
        view = await registry.restore_version(name, version)
    except KeyError:
        return _not_found(name)
    except StrategyBuilderError as exc:
        return JSONResponse(status_code=400, content={"error": str(exc)})
    await audit.log_strategy_event(name, "VERSION_RESTORED", {"version": version}, actor=current_user.username)
    return StrategyResponse.from_domain(view)


@router.post(
    "/{name}/versions/{version}/rollback",
    response_model=StrategyResponse,
    summary="Restore a version's definition and keep the current published/deployed status",
)
async def rollback_version(
    name: str, version: str, registry: StrategyRegistryServiceDep, audit: AuditServiceDep, current_user: CurrentUserDep
) -> StrategyResponse | JSONResponse:
    try:
        view = await registry.rollback_version(name, version)
    except KeyError:
        return _not_found(name)
    except StrategyBuilderError as exc:
        return JSONResponse(status_code=400, content={"error": str(exc)})
    await audit.log_strategy_event(name, "VERSION_ROLLED_BACK", {"version": version}, actor=current_user.username)
    return StrategyResponse.from_domain(view)
