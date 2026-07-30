"""
api/v1/routes/market.py

Development-testing REST endpoints for MarketDataService.

These endpoints exist ONLY for testing connectivity during development.
They are NOT production trading routes.

Endpoints:
  POST /market/connect       — open WebSocket connection
  POST /market/disconnect    — close WebSocket connection
  POST /market/subscribe     — subscribe to instruments
  POST /market/unsubscribe   — unsubscribe from instruments
  GET  /market/status        — current connection state and subscriptions
"""

from pydantic import BaseModel
from fastapi import APIRouter, HTTPException
from loguru import logger

from src.api.dependencies.market_data import MarketDataServiceDep
from src.infrastructure.dhan.market_feed.models import Instrument

router = APIRouter(prefix="/market", tags=["Market Data (Dev Testing)"])


# ── Request / Response schemas ────────────────────────────────────


class InstrumentIn(BaseModel):
    exchange_segment: str   # e.g. "NSE_EQ"
    security_id: str        # e.g. "13" for NIFTY 50 index

    def to_instrument(self) -> Instrument:
        return Instrument(
            exchange_segment=self.exchange_segment,
            security_id=self.security_id,
        )


class SubscribeRequest(BaseModel):
    instruments: list[InstrumentIn]
    mode: str = "ticker"    # "ticker" | "quote" | "full"


class StatusResponse(BaseModel):
    state: str
    subscriptions: dict


# ── Routes ────────────────────────────────────────────────────────


@router.post(
    "/connect",
    summary="Connect to Dhan Live Market Feed",
    description=(
        "Opens a WebSocket connection to `wss://api-feed.dhan.co`. "
        "Credentials are read from the environment — do not pass them here. "
        "Connection runs as a background task."
    ),
)
async def connect(service: MarketDataServiceDep) -> dict:
    await service.connect()
    return {"status": "connecting", "state": service.state.name}


@router.post(
    "/disconnect",
    summary="Disconnect from Dhan Live Market Feed",
    description=(
        "Sends RequestCode=12 (official Dhan disconnect) before closing. "
        "All subscriptions are preserved in memory for re-use after reconnect."
    ),
)
async def disconnect(service: MarketDataServiceDep) -> dict:
    await service.disconnect()
    return {"status": "disconnected", "state": service.state.name}


@router.post(
    "/subscribe",
    summary="Subscribe to market data",
    description=(
        "Subscribe up to 100 instruments per call (batched automatically). "
        "mode: 'ticker' (LTP only), 'quote' (full trade snapshot), 'full' (quote + depth).\n\n"
        "**NIFTY 50 index example:**\n"
        "```json\n"
        '{"instruments": [{"exchange_segment": "NSE_EQ", "security_id": "13"}], "mode": "ticker"}\n'
        "```\n\n"
        "**RELIANCE example:**\n"
        "```json\n"
        '{"instruments": [{"exchange_segment": "NSE_EQ", "security_id": "2885"}], "mode": "ticker"}\n'
        "```"
    ),
)
async def subscribe(body: SubscribeRequest, service: MarketDataServiceDep) -> dict:
    if not service.is_connected:
        raise HTTPException(
            status_code=400,
            detail="Not connected. Call POST /market/connect first.",
        )
    try:
        instruments = [i.to_instrument() for i in body.instruments]
        await service.subscribe(instruments, mode=body.mode)
        return {
            "status": "subscribed",
            "mode": body.mode,
            "count": len(instruments),
        }
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@router.post(
    "/unsubscribe",
    summary="Unsubscribe from market data",
)
async def unsubscribe(body: SubscribeRequest, service: MarketDataServiceDep) -> dict:
    if not service.is_connected:
        raise HTTPException(
            status_code=400,
            detail="Not connected. Call POST /market/connect first.",
        )
    try:
        instruments = [i.to_instrument() for i in body.instruments]
        await service.unsubscribe(instruments, mode=body.mode)
        return {
            "status": "unsubscribed",
            "mode": body.mode,
            "count": len(instruments),
        }
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@router.get(
    "/status",
    response_model=StatusResponse,
    summary="Get connection status and active subscriptions",
)
async def status(service: MarketDataServiceDep) -> StatusResponse:
    return StatusResponse(
        state=service.state.name,
        subscriptions=service.get_subscriptions(),
    )
