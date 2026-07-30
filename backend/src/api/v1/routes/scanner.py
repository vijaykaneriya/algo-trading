"""
api/v1/routes/scanner.py

Market Scanner endpoints.

Prefix: /api/v1/scanner (registered in app.py)

POST /scanner/run binds the ScannerMarketDataAdapter to the app's shared
MarketDataService on every call (bind() is idempotent — see
ScannerMarketDataAdapter) before running the pipeline. This is the same
lazy-self-initializing pattern refresh() uses for DhanInstrumentProvider
in Step 10.5's api/v1/routes/instrument.py — there's no separate
"connect the scanner to live data" endpoint; it wires itself in on first
real use.
"""

from dataclasses import asdict

from fastapi import APIRouter

from src.api.dependencies.market_data import MarketDataServiceDep
from src.api.dependencies.scanner import ScannerConfigDep, ScannerEngineDep, ScannerMarketDataAdapterDep
from src.api.v1.schemas.scanner import (
    CandidateInstrumentResponse,
    CandidatesResponse,
    ScannerConfigResponse,
    ScannerConfigUpdateRequest,
    ScannerRunResponse,
    ScannerStatisticsResponse,
)

router = APIRouter(prefix="/scanner", tags=["Market Scanner"])


@router.get("/candidates", response_model=CandidatesResponse, summary="Get the current ranked candidate list")
async def get_candidates(engine: ScannerEngineDep) -> CandidatesResponse:
    candidates = engine.get_candidates()
    return CandidatesResponse(count=len(candidates), candidates=[CandidateInstrumentResponse.from_domain(c) for c in candidates])


@router.get("/rejected", response_model=CandidatesResponse, summary="Get every instrument rejected in the most recent run")
async def get_rejected(engine: ScannerEngineDep) -> CandidatesResponse:
    rejected = engine.get_rejected()
    return CandidatesResponse(count=len(rejected), candidates=[CandidateInstrumentResponse.from_domain(c) for c in rejected])


@router.get("/statistics", response_model=ScannerStatisticsResponse, summary="Get aggregate scanner statistics")
async def get_statistics(engine: ScannerEngineDep) -> ScannerStatisticsResponse:
    stats = engine.get_statistics()
    return ScannerStatisticsResponse(**asdict(stats))


@router.get("/config", response_model=ScannerConfigResponse, summary="Get the current scanner configuration")
async def get_config(config: ScannerConfigDep) -> ScannerConfigResponse:
    return ScannerConfigResponse.from_domain(config)


@router.post(
    "/config",
    response_model=ScannerConfigResponse,
    summary="Update the scanner configuration",
    description="Only the fields you send are changed. Mutates the shared config in place — the next run() sees it immediately.",
)
async def update_config(request: ScannerConfigUpdateRequest, config: ScannerConfigDep) -> ScannerConfigResponse:
    updates = request.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(config, field, value)
    return ScannerConfigResponse.from_domain(config)


@router.post(
    "/run",
    response_model=ScannerRunResponse,
    summary="Force an immediate scan (fetch watchlist, filter, score, rank)",
)
async def run(
    engine: ScannerEngineDep, adapter: ScannerMarketDataAdapterDep, market_data_service: MarketDataServiceDep
) -> ScannerRunResponse:
    adapter.bind(market_data_service)  # idempotent
    result = await engine.run(reason="manual")
    return ScannerRunResponse(
        reason=result.reason,
        total_scanned=result.total_scanned,
        accepted=len(result.candidates),
        rejected=len(result.rejected),
        timestamp=result.timestamp,
    )
