"""
api/v1/routes/instrument.py

Instrument Selection Engine endpoints.

Prefix: /api/v1/instrument (registered in app.py)

refresh() lazily starts the underlying DhanInstrumentProvider connection
on first call (start() is idempotent) — there's no separate "connect"
endpoint in this step's spec, so the simplest correct behavior is
self-initializing on first real use rather than requiring an operator to
remember a connect step before the very first refresh.
"""

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from src.api.dependencies.index_underlying import IndexUnderlyingRegistryDep
from src.api.dependencies.instrument import (
    InstrumentCacheDep,
    InstrumentConfigDep,
    InstrumentProviderDep,
    InstrumentSelectionEngineDep,
)
from src.api.v1.schemas.instrument import (
    CacheStatsResponse,
    ConfigResponse,
    ConfigUpdateRequest,
    IndexUnderlyingResponse,
    InstrumentMetadataResponse,
    RefreshResponse,
    WatchlistResponse,
)
from src.infrastructure.dhan.exceptions import DhanAPIError, DhanNetworkError

router = APIRouter(prefix="/instrument", tags=["Instrument Selection Engine"])


@router.get(
    "/underlyings",
    response_model=list[IndexUnderlyingResponse],
    summary="List supported index underlyings for the Strategy Builder's Market Selection dropdown",
    description=(
        "Enterprise Instrument Selection Framework — the static catalog of index underlyings "
        "resolution supports this round. Server-driven so adding a new index later needs no "
        "frontend change. No I/O — pure catalog lookup, does not touch Dhan."
    ),
)
async def list_underlyings(registry: IndexUnderlyingRegistryDep) -> list[IndexUnderlyingResponse]:
    return [IndexUnderlyingResponse.from_domain(d) for d in registry.get_all()]


def _error_response(exc: Exception) -> JSONResponse:
    if isinstance(exc, DhanAPIError):
        return JSONResponse(
            status_code=exc.http_status,
            content={"error": exc.error_message, "errorCode": exc.error_code, "errorType": exc.error_type},
        )
    return JSONResponse(status_code=502, content={"error": str(exc), "errorCode": "NETWORK_ERROR"})


@router.get("/watchlist", response_model=WatchlistResponse, summary="Get the current instrument watchlist")
async def get_watchlist(engine: InstrumentSelectionEngineDep, config: InstrumentConfigDep) -> WatchlistResponse:
    instruments = engine.get_watchlist()
    return WatchlistResponse(
        underlying=config.underlying_symbol,
        expiry=engine.get_current_expiry(),
        atm_strike=engine.get_current_atm(),
        count=len(instruments),
        instruments=[InstrumentMetadataResponse.from_domain(i) for i in instruments],
    )


@router.get("/current-atm", summary="Get the current ATM strike")
async def get_current_atm(engine: InstrumentSelectionEngineDep) -> dict:
    return {"atm_strike": engine.get_current_atm()}


@router.get("/current-expiry", summary="Get the currently selected expiry")
async def get_current_expiry(engine: InstrumentSelectionEngineDep) -> dict:
    expiry = engine.get_current_expiry()
    return {"expiry": expiry.isoformat() if expiry else None}


@router.post(
    "/refresh",
    response_model=RefreshResponse,
    summary="Force an immediate full refresh (resolve expiry, rebuild watchlist, subscribe/unsubscribe)",
)
async def refresh(
    engine: InstrumentSelectionEngineDep, provider: InstrumentProviderDep
) -> RefreshResponse | JSONResponse:
    try:
        await provider.start()  # idempotent — connects on first real use
        snapshot = await engine.refresh(reason="manual")
    except (DhanAPIError, DhanNetworkError) as exc:
        return _error_response(exc)
    return RefreshResponse(
        reason=snapshot.reason,
        total=len(snapshot.instruments),
        added=len(snapshot.added),
        removed=len(snapshot.removed),
        updated=len(snapshot.updated),
    )


@router.get("/config", response_model=ConfigResponse, summary="Get the current instrument selection configuration")
async def get_config(config: InstrumentConfigDep) -> ConfigResponse:
    return ConfigResponse.from_domain(config)


@router.post(
    "/config",
    response_model=ConfigResponse,
    summary="Update the instrument selection configuration",
    description="Only the fields you send are changed. Mutates the shared config in place — every service sees the update immediately.",
)
async def update_config(request: ConfigUpdateRequest, config: InstrumentConfigDep) -> ConfigResponse:
    updates = request.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(config, field, value)
    return ConfigResponse.from_domain(config)


@router.get("/cache", response_model=CacheStatsResponse, summary="Get instrument cache statistics")
async def get_cache_stats(cache: InstrumentCacheDep) -> CacheStatsResponse:
    return CacheStatsResponse(**cache.stats())


@router.delete("/cache", summary="Invalidate the instrument cache (expiry list + option chains)")
async def clear_cache(cache: InstrumentCacheDep) -> dict:
    cache.invalidate_all()
    return {"status": "cache cleared"}
