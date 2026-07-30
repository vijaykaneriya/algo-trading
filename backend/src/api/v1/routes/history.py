"""
api/v1/routes/history.py

Historical Market Data endpoints.

Prefix: /api/v1/history (registered in app.py)

These endpoints only download and return OHLCV candles — no indicators,
no strategy logic, no persistence. Business logic lives entirely in
HistoricalDataService; routers only translate HTTP <-> service calls.
"""

from datetime import datetime

from fastapi import APIRouter, Query
from fastapi.responses import JSONResponse

from src.api.dependencies.historical_data import HistoricalDataServiceDep
from src.api.v1.schemas.historical import HistoricalCandlesResponse
from src.core.exceptions import ValidationError
from src.domain.entities.interval import CandleInterval
from src.infrastructure.dhan.exceptions import DhanAPIError, DhanNetworkError

router = APIRouter(prefix="/history", tags=["Historical Market Data"])


def _error_response(exc: Exception) -> JSONResponse:
    """Translate service/infra exceptions into a structured JSON error response."""
    if isinstance(exc, ValidationError):
        return JSONResponse(status_code=exc.status_code, content={"error": exc.message})
    if isinstance(exc, DhanAPIError):
        return JSONResponse(
            status_code=exc.http_status,
            content={
                "error": exc.error_message,
                "errorCode": exc.error_code,
                "errorType": exc.error_type,
            },
        )
    # DhanNetworkError — treat as 502 Bad Gateway
    return JSONResponse(status_code=502, content={"error": str(exc), "errorCode": "NETWORK_ERROR"})


async def _get_history(
    service: HistoricalDataServiceDep,
    symbol: str,
    exchange: str,
    interval: CandleInterval,
    from_date: datetime,
    to_date: datetime,
) -> HistoricalCandlesResponse | JSONResponse:
    try:
        candles = await service.get_history(
            symbol=symbol,
            exchange=exchange,
            interval=interval,
            from_date=from_date,
            to_date=to_date,
        )
    except (ValidationError, DhanAPIError, DhanNetworkError) as exc:
        return _error_response(exc)
    return HistoricalCandlesResponse.build(
        symbol=symbol, exchange=exchange, interval=interval, candles=candles
    )


@router.get(
    "",
    response_model=HistoricalCandlesResponse,
    summary="Get Historical Candles",
    description=(
        "Downloads historical OHLCV candles for one instrument.\n\n"
        "`symbol` is the Dhan **securityId** (same convention as `/market/subscribe`, "
        "e.g. `13` for NIFTY 50, `2885` for RELIANCE) — human-readable symbol lookup "
        "will be added by a future Instrument Master module.\n\n"
        "**Example:** `/api/v1/history?symbol=13&exchange=IDX_I&interval=5m"
        "&from_date=2024-01-01&to_date=2024-01-10`"
    ),
)
async def get_history(
    service: HistoricalDataServiceDep,
    symbol: str = Query(..., description="Dhan securityId, e.g. '13' for NIFTY 50"),
    exchange: str = Query(..., description="Dhan exchange segment: NSE_EQ | BSE_EQ | IDX_I"),
    interval: CandleInterval = Query(..., description="Candle timeframe"),
    from_date: datetime = Query(..., description="Range start (YYYY-MM-DD or ISO datetime)"),
    to_date: datetime = Query(..., description="Range end (YYYY-MM-DD or ISO datetime)"),
) -> HistoricalCandlesResponse | JSONResponse:
    return await _get_history(service, symbol, exchange, interval, from_date, to_date)


@router.get(
    "/{symbol}",
    response_model=HistoricalCandlesResponse,
    summary="Get Historical Candles for a Symbol",
    description=(
        "Same as `GET /history` but with `symbol` as a path parameter.\n\n"
        "**Example:** `/api/v1/history/13?exchange=IDX_I&interval=1d"
        "&from_date=2024-01-01&to_date=2024-06-30`"
    ),
)
async def get_history_for_symbol(
    symbol: str,
    service: HistoricalDataServiceDep,
    exchange: str = Query(..., description="Dhan exchange segment: NSE_EQ | BSE_EQ | IDX_I"),
    interval: CandleInterval = Query(..., description="Candle timeframe"),
    from_date: datetime = Query(..., description="Range start (YYYY-MM-DD or ISO datetime)"),
    to_date: datetime = Query(..., description="Range end (YYYY-MM-DD or ISO datetime)"),
) -> HistoricalCandlesResponse | JSONResponse:
    return await _get_history(service, symbol, exchange, interval, from_date, to_date)
