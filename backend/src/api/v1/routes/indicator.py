"""
api/v1/routes/indicator.py

Technical Indicator endpoints (development / testing).

Prefix: /api/v1/indicator (registered in app.py)

Flow for every route:
  1. Fetch historical candles via HistoricalDataService
  2. Calculate the requested indicator via IndicatorService
  3. Return JSON

No trading logic, no strategy execution, no Dhan Trading API calls — this
module only computes indicator values from already-downloaded candles.
"""

from collections.abc import Callable
from datetime import datetime

from fastapi import APIRouter, Query
from fastapi.responses import JSONResponse

from src.api.dependencies.historical_data import HistoricalDataServiceDep
from src.api.dependencies.indicator import IndicatorServiceDep
from src.api.v1.schemas.indicator import IndicatorResponse, MACDResponse
from src.core.exceptions import ValidationError
from src.domain.entities.candle import Candle
from src.domain.entities.interval import CandleInterval
from src.infrastructure.dhan.exceptions import DhanAPIError, DhanNetworkError

router = APIRouter(prefix="/indicator", tags=["Technical Indicators (Dev Testing)"])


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


async def _fetch_and_calculate(
    historical_service: HistoricalDataServiceDep,
    symbol: str,
    exchange: str,
    interval: CandleInterval,
    from_date: datetime,
    to_date: datetime,
    calculate: Callable[[list[Candle]], object],
) -> object | JSONResponse:
    """Shared fetch → calculate → error-translate pipeline for every indicator route."""
    try:
        candles = await historical_service.get_history(
            symbol=symbol, exchange=exchange, interval=interval, from_date=from_date, to_date=to_date
        )
        return calculate(candles)
    except (ValidationError, DhanAPIError, DhanNetworkError) as exc:
        return _error_response(exc)


# ── SMA ───────────────────────────────────────────────────────────


@router.get(
    "/sma",
    response_model=IndicatorResponse,
    summary="Simple Moving Average",
    description="Downloads candles via HistoricalDataService, then computes SMA over `period` candles.",
)
async def get_sma(
    historical_service: HistoricalDataServiceDep,
    indicator_service: IndicatorServiceDep,
    symbol: str = Query(..., description="Dhan securityId, e.g. '13' for NIFTY 50"),
    exchange: str = Query(..., description="Dhan exchange segment: NSE_EQ | BSE_EQ | IDX_I"),
    interval: CandleInterval = Query(..., description="Candle timeframe"),
    from_date: datetime = Query(..., alias="from", description="Range start"),
    to_date: datetime = Query(..., alias="to", description="Range end"),
    period: int = Query(20, ge=1, le=1000, description="SMA period"),
) -> IndicatorResponse | JSONResponse:
    result = await _fetch_and_calculate(
        historical_service,
        symbol,
        exchange,
        interval,
        from_date,
        to_date,
        lambda candles: indicator_service.calculate_sma(candles, period=period),
    )
    if isinstance(result, JSONResponse):
        return result
    return IndicatorResponse.build(
        symbol=symbol, exchange=exchange, interval=interval, indicator=f"SMA_{period}", points=result
    )


# ── EMA ───────────────────────────────────────────────────────────


@router.get(
    "/ema",
    response_model=IndicatorResponse,
    summary="Exponential Moving Average",
    description="Downloads candles via HistoricalDataService, then computes EMA over `period` candles.",
)
async def get_ema(
    historical_service: HistoricalDataServiceDep,
    indicator_service: IndicatorServiceDep,
    symbol: str = Query(..., description="Dhan securityId, e.g. '13' for NIFTY 50"),
    exchange: str = Query(..., description="Dhan exchange segment: NSE_EQ | BSE_EQ | IDX_I"),
    interval: CandleInterval = Query(..., description="Candle timeframe"),
    from_date: datetime = Query(..., alias="from", description="Range start"),
    to_date: datetime = Query(..., alias="to", description="Range end"),
    period: int = Query(21, ge=1, le=1000, description="EMA period (e.g. 9 or 21)"),
) -> IndicatorResponse | JSONResponse:
    result = await _fetch_and_calculate(
        historical_service,
        symbol,
        exchange,
        interval,
        from_date,
        to_date,
        lambda candles: indicator_service.calculate_ema(candles, period=period),
    )
    if isinstance(result, JSONResponse):
        return result
    return IndicatorResponse.build(
        symbol=symbol, exchange=exchange, interval=interval, indicator=f"EMA_{period}", points=result
    )


# ── RSI ───────────────────────────────────────────────────────────


@router.get(
    "/rsi",
    response_model=IndicatorResponse,
    summary="Relative Strength Index",
    description=(
        "Downloads candles via HistoricalDataService, then computes RSI over `period` "
        "price changes using Wilder's smoothing (matches TradingView's default RSI)."
    ),
)
async def get_rsi(
    historical_service: HistoricalDataServiceDep,
    indicator_service: IndicatorServiceDep,
    symbol: str = Query(..., description="Dhan securityId, e.g. '13' for NIFTY 50"),
    exchange: str = Query(..., description="Dhan exchange segment: NSE_EQ | BSE_EQ | IDX_I"),
    interval: CandleInterval = Query(..., description="Candle timeframe"),
    from_date: datetime = Query(..., alias="from", description="Range start"),
    to_date: datetime = Query(..., alias="to", description="Range end"),
    period: int = Query(14, ge=1, le=1000, description="RSI period"),
) -> IndicatorResponse | JSONResponse:
    result = await _fetch_and_calculate(
        historical_service,
        symbol,
        exchange,
        interval,
        from_date,
        to_date,
        lambda candles: indicator_service.calculate_rsi(candles, period=period),
    )
    if isinstance(result, JSONResponse):
        return result
    return IndicatorResponse.build(
        symbol=symbol, exchange=exchange, interval=interval, indicator=f"RSI_{period}", points=result
    )


# ── ATR ───────────────────────────────────────────────────────────


@router.get(
    "/atr",
    response_model=IndicatorResponse,
    summary="Average True Range",
    description=(
        "Downloads candles via HistoricalDataService, then computes ATR over `period` "
        "candles using Wilder's smoothing (matches TradingView's default ATR)."
    ),
)
async def get_atr(
    historical_service: HistoricalDataServiceDep,
    indicator_service: IndicatorServiceDep,
    symbol: str = Query(..., description="Dhan securityId, e.g. '13' for NIFTY 50"),
    exchange: str = Query(..., description="Dhan exchange segment: NSE_EQ | BSE_EQ | IDX_I"),
    interval: CandleInterval = Query(..., description="Candle timeframe"),
    from_date: datetime = Query(..., alias="from", description="Range start"),
    to_date: datetime = Query(..., alias="to", description="Range end"),
    period: int = Query(14, ge=1, le=1000, description="ATR period"),
) -> IndicatorResponse | JSONResponse:
    result = await _fetch_and_calculate(
        historical_service,
        symbol,
        exchange,
        interval,
        from_date,
        to_date,
        lambda candles: indicator_service.calculate_atr(candles, period=period),
    )
    if isinstance(result, JSONResponse):
        return result
    return IndicatorResponse.build(
        symbol=symbol, exchange=exchange, interval=interval, indicator=f"ATR_{period}", points=result
    )


# ── VWAP ──────────────────────────────────────────────────────────


@router.get(
    "/vwap",
    response_model=IndicatorResponse,
    summary="Volume Weighted Average Price",
    description=(
        "Downloads candles via HistoricalDataService, then computes a cumulative VWAP "
        "across them. No period parameter — VWAP has no fixed lookback window. "
        "Pass a single trading session's intraday candles to match TradingView's "
        "intraday VWAP (this endpoint does not reset VWAP per session)."
    ),
)
async def get_vwap(
    historical_service: HistoricalDataServiceDep,
    indicator_service: IndicatorServiceDep,
    symbol: str = Query(..., description="Dhan securityId, e.g. '13' for NIFTY 50"),
    exchange: str = Query(..., description="Dhan exchange segment: NSE_EQ | BSE_EQ | IDX_I"),
    interval: CandleInterval = Query(..., description="Candle timeframe"),
    from_date: datetime = Query(..., alias="from", description="Range start"),
    to_date: datetime = Query(..., alias="to", description="Range end"),
) -> IndicatorResponse | JSONResponse:
    result = await _fetch_and_calculate(
        historical_service,
        symbol,
        exchange,
        interval,
        from_date,
        to_date,
        lambda candles: indicator_service.calculate_vwap(candles),
    )
    if isinstance(result, JSONResponse):
        return result
    return IndicatorResponse.build(
        symbol=symbol, exchange=exchange, interval=interval, indicator="VWAP", points=result
    )


# ── MACD ──────────────────────────────────────────────────────────


@router.get(
    "/macd",
    response_model=MACDResponse,
    summary="MACD (Moving Average Convergence Divergence)",
    description=(
        "Downloads candles via HistoricalDataService, then computes MACD line, "
        "signal line, and histogram. Defaults (12, 26, 9) match TradingView's "
        "standard MACD settings."
    ),
)
async def get_macd(
    historical_service: HistoricalDataServiceDep,
    indicator_service: IndicatorServiceDep,
    symbol: str = Query(..., description="Dhan securityId, e.g. '13' for NIFTY 50"),
    exchange: str = Query(..., description="Dhan exchange segment: NSE_EQ | BSE_EQ | IDX_I"),
    interval: CandleInterval = Query(..., description="Candle timeframe"),
    from_date: datetime = Query(..., alias="from", description="Range start"),
    to_date: datetime = Query(..., alias="to", description="Range end"),
    fast: int = Query(12, ge=1, le=1000, description="Fast EMA period"),
    slow: int = Query(26, ge=1, le=1000, description="Slow EMA period"),
    signal: int = Query(9, ge=1, le=1000, description="Signal line EMA period"),
) -> MACDResponse | JSONResponse:
    result = await _fetch_and_calculate(
        historical_service,
        symbol,
        exchange,
        interval,
        from_date,
        to_date,
        lambda candles: indicator_service.calculate_macd(
            candles, fast_period=fast, slow_period=slow, signal_period=signal
        ),
    )
    if isinstance(result, JSONResponse):
        return result
    return MACDResponse.build(
        symbol=symbol,
        exchange=exchange,
        interval=interval,
        indicator=f"MACD_{fast}_{slow}_{signal}",
        points=result,
    )
