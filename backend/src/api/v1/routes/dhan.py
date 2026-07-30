"""
api/v1/routes/dhan.py

Dhan connectivity test endpoints.

All routes are read-only GET/POST operations — no trading, no mutations.
Each route delegates entirely to DhanService; no business logic lives here.

Prefix: /api/v1/dhan  (registered in app.py)
"""

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from src.api.dependencies.dhan import DhanServiceDep
from src.api.v1.schemas.dhan import (
    DailyHistoricalRequest,
    FundLimitResponse,
    HistoricalDataResponse,
    HoldingItem,
    IntradayHistoricalRequest,
    OrderItem,
    PositionItem,
    ProfileResponse,
)
from src.infrastructure.dhan.exceptions import DhanAPIError, DhanNetworkError

router = APIRouter(prefix="/dhan", tags=["Dhan Connectivity"])


def _dhan_error_response(exc: DhanAPIError | DhanNetworkError) -> JSONResponse:
    """Translate a Dhan exception into a structured JSON error response."""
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
    return JSONResponse(
        status_code=502,
        content={"error": exc.message, "errorCode": "NETWORK_ERROR"},
    )


# ── Profile ───────────────────────────────────────────────────────


@router.get(
    "/profile",
    response_model=ProfileResponse,
    summary="Get User Profile",
    description=(
        "Fetches Dhan user profile and verifies the access token is valid. "
        "Recommended as the first connectivity test after configuration. "
        "Source: https://dhanhq.co/docs/v2/authentication/#user-profile"
    ),
)
async def get_profile(service: DhanServiceDep) -> ProfileResponse | JSONResponse:
    try:
        return await service.get_profile()
    except (DhanAPIError, DhanNetworkError) as exc:
        return _dhan_error_response(exc)


# ── Holdings ──────────────────────────────────────────────────────


@router.get(
    "/holdings",
    response_model=list[HoldingItem],
    summary="Get Holdings",
    description=(
        "Returns all equity holdings (T+1 and delivered). "
        "Source: https://dhanhq.co/docs/v2/portfolio/#holdings"
    ),
)
async def get_holdings(service: DhanServiceDep) -> list[HoldingItem] | JSONResponse:
    try:
        return await service.get_holdings()
    except (DhanAPIError, DhanNetworkError) as exc:
        return _dhan_error_response(exc)


# ── Positions ─────────────────────────────────────────────────────


@router.get(
    "/positions",
    response_model=list[PositionItem],
    summary="Get Positions",
    description=(
        "Returns all open positions for the day including F&O carryforward. "
        "Source: https://dhanhq.co/docs/v2/portfolio/#positions"
    ),
)
async def get_positions(service: DhanServiceDep) -> list[PositionItem] | JSONResponse:
    try:
        return await service.get_positions()
    except (DhanAPIError, DhanNetworkError) as exc:
        return _dhan_error_response(exc)


# ── Fund Limit ────────────────────────────────────────────────────


@router.get(
    "/funds",
    response_model=FundLimitResponse,
    summary="Get Fund Limit",
    description=(
        "Returns account balance, utilised margin, collateral, and withdrawable amount. "
        "Source: https://dhanhq.co/docs/v2/funds/#fund-limit"
    ),
)
async def get_funds(service: DhanServiceDep) -> FundLimitResponse | JSONResponse:
    try:
        return await service.get_fund_limit()
    except (DhanAPIError, DhanNetworkError) as exc:
        return _dhan_error_response(exc)


# ── Orders ────────────────────────────────────────────────────────


@router.get(
    "/orders",
    response_model=list[OrderItem],
    summary="Get Order Book",
    description=(
        "Returns all orders placed today with their latest status. "
        "Source: https://dhanhq.co/docs/v2/orders/#order-book"
    ),
)
async def get_orders(service: DhanServiceDep) -> list[OrderItem] | JSONResponse:
    try:
        return await service.get_orders()
    except (DhanAPIError, DhanNetworkError) as exc:
        return _dhan_error_response(exc)


# ── Historical Data ───────────────────────────────────────────────


@router.post(
    "/historical/daily",
    response_model=HistoricalDataResponse,
    summary="Get Daily Historical Data",
    description=(
        "Fetches daily OHLCV candles for any instrument. "
        "Data available back to the instrument's inception. "
        "Source: https://dhanhq.co/docs/v2/historical-data/#daily-historical-data\n\n"
        "**Example request body:**\n"
        "```json\n"
        '{"securityId": "1333", "exchangeSegment": "NSE_EQ", '
        '"instrument": "EQUITY", "expiryCode": 0, "oi": false, '
        '"fromDate": "2024-01-01", "toDate": "2024-01-31"}\n'
        "```"
    ),
)
async def get_daily_historical(
    request: DailyHistoricalRequest,
    service: DhanServiceDep,
) -> HistoricalDataResponse | JSONResponse:
    try:
        return await service.get_daily_historical(request)
    except (DhanAPIError, DhanNetworkError) as exc:
        return _dhan_error_response(exc)


@router.post(
    "/historical/intraday",
    response_model=HistoricalDataResponse,
    summary="Get Intraday Historical Data",
    description=(
        "Fetches intraday OHLCV candles (1, 5, 15, 25, or 60 min). "
        "Maximum 90 days of data per request. "
        "Source: https://dhanhq.co/docs/v2/historical-data/#intraday-historical-data\n\n"
        "**Example request body:**\n"
        "```json\n"
        '{"securityId": "1333", "exchangeSegment": "NSE_EQ", '
        '"instrument": "EQUITY", "interval": "5", "oi": false, '
        '"fromDate": "2024-01-01 09:15:00", "toDate": "2024-01-15 15:30:00"}\n'
        "```"
    ),
)
async def get_intraday_historical(
    request: IntradayHistoricalRequest,
    service: DhanServiceDep,
) -> HistoricalDataResponse | JSONResponse:
    try:
        return await service.get_intraday_historical(request)
    except (DhanAPIError, DhanNetworkError) as exc:
        return _dhan_error_response(exc)
