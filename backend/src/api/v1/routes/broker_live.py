"""
api/v1/routes/broker_live.py

DhanBroker connection/diagnostic endpoints — explicitly LIVE-mode-only,
unlike /broker/* (Step 10) which is IBroker-generic and works under
either mode. These routes are allowed to depend on DhanBroker concretely
(via DhanBrokerDep) because they exist specifically to expose Dhan
connection details an abstract IBroker has no vocabulary for.

Prefix: /api/v1/broker/live (registered in app.py)
"""

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from src.api.dependencies.broker import DhanBrokerDep
from src.api.dependencies.dhan import DhanServiceDep
from src.api.v1.schemas.broker import OrderResponse, PositionResponse
from src.api.v1.schemas.broker_live import LiveConnectResponse, LiveStatusResponse
from src.api.v1.schemas.dhan import FundLimitResponse, ProfileResponse
from src.infrastructure.dhan.exceptions import DhanAPIError, DhanNetworkError

router = APIRouter(prefix="/broker/live", tags=["Broker Simulator — Live (DhanBroker)"])


def _error_response(exc: Exception) -> JSONResponse:
    if isinstance(exc, DhanAPIError):
        return JSONResponse(
            status_code=exc.http_status,
            content={"error": exc.error_message, "errorCode": exc.error_code, "errorType": exc.error_type},
        )
    return JSONResponse(status_code=502, content={"error": str(exc), "errorCode": "NETWORK_ERROR"})


@router.get("/status", response_model=LiveStatusResponse, summary="Get DhanBroker connection/safety status")
async def get_live_status(broker: DhanBrokerDep) -> LiveStatusResponse:
    return LiveStatusResponse(
        connected=broker.is_connected,
        dry_run=broker.dry_run,
        emergency_stop=broker.emergency_stop_active,
        open_local_positions=len(await broker.get_open_positions()),
    )


@router.post(
    "/connect",
    response_model=LiveConnectResponse,
    summary="Connect to Dhan (authenticate + open the HTTP client)",
)
async def connect(broker: DhanBrokerDep, dhan_service: DhanServiceDep) -> LiveConnectResponse | JSONResponse:
    try:
        await broker.start()
        profile = await dhan_service.get_profile()
    except (DhanAPIError, DhanNetworkError) as exc:
        return _error_response(exc)
    return LiveConnectResponse(
        connected=True,
        dhan_client_id=profile.dhanClientId,
        token_validity=profile.tokenValidity,
        dry_run=broker.dry_run,
    )


@router.post(
    "/disconnect",
    response_model=LiveStatusResponse,
    summary="Disconnect from Dhan",
    description="Squares off every locally-tracked open position (gated by the same dry_run/emergency_stop as any order) before closing the connection.",
)
async def disconnect(broker: DhanBrokerDep) -> LiveStatusResponse:
    await broker.stop()
    return LiveStatusResponse(
        connected=broker.is_connected,
        dry_run=broker.dry_run,
        emergency_stop=broker.emergency_stop_active,
        open_local_positions=len(await broker.get_open_positions()),
    )


@router.get(
    "/account",
    response_model=ProfileResponse,
    summary="Get live Dhan account/profile information",
)
async def get_account(dhan_service: DhanServiceDep) -> ProfileResponse | JSONResponse:
    try:
        return await dhan_service.get_profile()
    except (DhanAPIError, DhanNetworkError) as exc:
        return _error_response(exc)


@router.get("/orders", response_model=list[OrderResponse], summary="Get live orders from Dhan's order book")
async def get_live_orders(broker: DhanBrokerDep) -> list[OrderResponse]:
    return [OrderResponse.from_domain(o) for o in await broker.get_orders()]


@router.get("/positions", response_model=list[PositionResponse], summary="Get live positions from Dhan")
async def get_live_positions(broker: DhanBrokerDep) -> list[PositionResponse]:
    return [PositionResponse.from_domain(p) for p in await broker.get_open_positions()]


@router.get("/funds", response_model=FundLimitResponse, summary="Get live account funds/margin from Dhan")
async def get_live_funds(dhan_service: DhanServiceDep) -> FundLimitResponse | JSONResponse:
    try:
        return await dhan_service.get_fund_limit()
    except (DhanAPIError, DhanNetworkError) as exc:
        return _error_response(exc)
