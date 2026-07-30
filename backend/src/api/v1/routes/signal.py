"""
api/v1/routes/signal.py

Signal Engine endpoint (development / testing).

Prefix: /api/v1/signal (registered in app.py)

POST /signal/evaluate:
  1. Fetch historical candles via HistoricalDataService
  2. Drop any still-forming trailing candle (SignalEngine.ensure_closed_candles)
  3. Calculate EMA(9), EMA(21), RSI(14), VWAP via IndicatorService
  4. Evaluate the requested strategy via SignalEngine
  5. Return the generated signal as JSON

No order placement, no Dhan Trading API calls, no paper trading, no risk
management — this module only evaluates data and returns
BUY_CALL / BUY_PUT / HOLD.

Since Step 14, every evaluation is also persisted (PersistenceService)
for GET /signals/history — an additive change to this route only, not to
SignalEngine itself.
"""

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from src.api.dependencies.database import PersistenceServiceDep
from src.api.dependencies.historical_data import HistoricalDataServiceDep
from src.api.dependencies.indicator import IndicatorServiceDep
from src.api.dependencies.signal_engine import SignalEngineDep
from src.api.v1.schemas.signal import SignalEvaluateRequest, SignalResponse
from src.core.exceptions import ValidationError
from src.domain.entities.interval import CandleInterval
from src.infrastructure.dhan.exceptions import DhanAPIError, DhanNetworkError
from src.services.signal_engine import SignalEngine

router = APIRouter(prefix="/signal", tags=["Signal Engine (Dev Testing)"])

# Default lookback when the caller doesn't specify from_date/to_date —
# generous enough to warm up EMA(21) (the longest-period indicator here)
# with real margin, scaled to how much wall-clock time each interval covers.
_DEFAULT_LOOKBACK: dict[CandleInterval, timedelta] = {
    CandleInterval.ONE_MINUTE: timedelta(days=3),
    CandleInterval.FIVE_MINUTE: timedelta(days=10),
    CandleInterval.FIFTEEN_MINUTE: timedelta(days=20),
    CandleInterval.THIRTY_MINUTE: timedelta(days=40),
    CandleInterval.ONE_HOUR: timedelta(days=60),
    CandleInterval.ONE_DAY: timedelta(days=250),
}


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
    return JSONResponse(status_code=502, content={"error": str(exc), "errorCode": "NETWORK_ERROR"})


@router.post(
    "/evaluate",
    response_model=SignalResponse,
    summary="Evaluate a strategy and return BUY_CALL / BUY_PUT / HOLD",
    description=(
        "Loads historical candles, computes EMA(9), EMA(21), RSI(14), and VWAP, "
        "then evaluates the requested strategy against the latest **closed** candle "
        "(a still-forming trailing candle is dropped before evaluation). "
        "No orders are placed — this endpoint only returns a signal.\n\n"
        "**Example request body:**\n"
        "```json\n"
        '{"symbol": "13", "exchange": "IDX_I", "timeframe": "5m"}\n'
        "```"
    ),
)
async def evaluate_signal(
    request: SignalEvaluateRequest,
    historical_service: HistoricalDataServiceDep,
    indicator_service: IndicatorServiceDep,
    signal_engine: SignalEngineDep,
    persistence: PersistenceServiceDep,
) -> SignalResponse | JSONResponse:
    try:
        to_date = request.to_date or datetime.now(timezone.utc)
        from_date = request.from_date or (to_date - _DEFAULT_LOOKBACK[request.timeframe])

        candles = await historical_service.get_history(
            symbol=request.symbol,
            exchange=request.exchange,
            interval=request.timeframe,
            from_date=from_date,
            to_date=to_date,
        )
        candles = SignalEngine.ensure_closed_candles(candles, request.timeframe)

        ema_fast = indicator_service.calculate_ema(candles, period=9)
        ema_slow = indicator_service.calculate_ema(candles, period=21)
        rsi = indicator_service.calculate_rsi(candles, period=14)
        vwap = indicator_service.calculate_vwap(candles)

        result = signal_engine.evaluate(
            strategy_name=request.strategy,
            symbol=request.symbol,
            timeframe=request.timeframe,
            candles=candles,
            ema_fast=ema_fast,
            ema_slow=ema_slow,
            rsi=rsi,
            vwap=vwap,
        )
    except (ValidationError, DhanAPIError, DhanNetworkError) as exc:
        return _error_response(exc)

    await persistence.record_signal(result)
    return SignalResponse.from_result(result)
