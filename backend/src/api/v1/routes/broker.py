"""
api/v1/routes/broker.py

Broker Simulator endpoints (development / testing).

Prefix: /api/v1/broker (registered in app.py)

Every route talks to `IBroker` via the shared registry singleton
(api/dependencies/broker.py) — never to PaperBroker by name. No real
orders are placed anywhere in this module.
"""

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from src.api.dependencies.broker import BrokerDep, BrokerRegistryDep
from src.api.dependencies.orchestrator import TradingOrchestratorDep
from src.api.v1.schemas.broker import (
    ChangeModeRequest,
    OrderResponse,
    PnLResponse,
    PositionResponse,
    StatusResponse,
    TradeResponse,
    WalletResponse,
)
from src.core.config import get_settings
from src.services.trading_orchestrator import SAFE_BROKER_SWITCH_STATES

router = APIRouter(prefix="/broker", tags=["Broker Simulator (Dev Testing)"])


@router.post("/start", response_model=StatusResponse, summary="Start the broker session")
async def start_broker(registry: BrokerRegistryDep) -> StatusResponse:
    await registry.broker.start()
    return StatusResponse(status="started", is_active=True, mode=registry.mode)


@router.post(
    "/stop",
    response_model=StatusResponse,
    summary="Stop the broker session",
    description="Force-closes every open position at its last known price with reason MARKET_CLOSE, then halts new orders.",
)
async def stop_broker(registry: BrokerRegistryDep) -> StatusResponse:
    await registry.broker.stop()
    return StatusResponse(status="stopped", is_active=False, mode=registry.mode)


@router.get("/wallet", response_model=WalletResponse, summary="Get the virtual wallet")
async def get_wallet(broker: BrokerDep) -> WalletResponse:
    return WalletResponse.from_domain(await broker.get_wallet())


@router.get("/open-positions", response_model=list[PositionResponse], summary="Get open positions")
async def get_open_positions(broker: BrokerDep) -> list[PositionResponse]:
    return [PositionResponse.from_domain(p) for p in await broker.get_open_positions()]


@router.get("/orders", response_model=list[OrderResponse], summary="Get the order book")
async def get_orders(broker: BrokerDep) -> list[OrderResponse]:
    return [OrderResponse.from_domain(o) for o in await broker.get_orders()]


@router.get("/trades", response_model=list[TradeResponse], summary="Get the trade book")
async def get_trades(broker: BrokerDep) -> list[TradeResponse]:
    return [TradeResponse.from_domain(t) for t in await broker.get_trades()]


@router.get("/pnl", response_model=PnLResponse, summary="Get a P&L summary")
async def get_pnl(broker: BrokerDep) -> PnLResponse:
    wallet = await broker.get_wallet()
    trades = await broker.get_trades()
    winning = sum(1 for t in trades if t.net_pnl > 0)
    losing = sum(1 for t in trades if t.net_pnl <= 0)
    win_rate = (winning / len(trades) * 100) if trades else 0.0
    return PnLResponse(
        realised_pnl=wallet.realised_profit,
        unrealised_pnl=wallet.unrealised_profit,
        total_charges=wallet.total_charges,
        net_pnl=wallet.realised_profit + wallet.unrealised_profit - wallet.total_charges,
        trade_count=len(trades),
        winning_trades=winning,
        losing_trades=losing,
        win_rate_percent=win_rate,
    )


@router.post(
    "/reset",
    response_model=WalletResponse,
    summary="Reset the broker to its initial state",
    description="Restores initial capital and clears all positions, orders, and trades. PAPER mode only, by nature.",
)
async def reset_broker(broker: BrokerDep) -> WalletResponse:
    await broker.reset()
    return WalletResponse.from_domain(await broker.get_wallet())


@router.get(
    "/mode",
    response_model=StatusResponse,
    summary="Get the currently active trading mode",
)
async def get_mode(registry: BrokerRegistryDep) -> StatusResponse:
    is_active = bool(getattr(registry.broker, "is_connected", True))
    return StatusResponse(status="ok", is_active=is_active, mode=registry.mode)


@router.post(
    "/change-mode",
    response_model=StatusResponse,
    summary="Switch between PAPER and LIVE trading mode",
    description=(
        "Swaps the active IBroker implementation between PaperBroker and DhanBroker. "
        "Switching to LIVE does NOT by itself place real orders — DhanBroker also "
        "requires DHAN_BROKER_DRY_RUN=false and a successful /broker/live/connect "
        "before any order actually reaches Dhan. Rejected with 409 unless the "
        "orchestrator is idle (READY/STOPPED/FAILED) — swapping the broker underneath "
        "a running orchestrator is never safe."
    ),
)
async def change_mode(
    request: ChangeModeRequest, registry: BrokerRegistryDep, orchestrator: TradingOrchestratorDep
) -> StatusResponse | JSONResponse:
    if request.mode is registry.mode:
        return StatusResponse(status="mode unchanged", is_active=True, mode=registry.mode)

    if orchestrator.state not in SAFE_BROKER_SWITCH_STATES:
        return JSONResponse(
            status_code=409,
            content={
                "error": f"Cannot switch trading mode while orchestrator is {orchestrator.state.value}. "
                "Stop the orchestrator first."
            },
        )

    try:
        registry.change_mode(request.mode, get_settings())
    except NotImplementedError as exc:
        return JSONResponse(status_code=501, content={"error": str(exc)})

    try:
        orchestrator.set_broker(registry.broker)
    except ValueError as exc:
        return JSONResponse(status_code=409, content={"error": str(exc)})

    return StatusResponse(status="mode changed", is_active=True, mode=registry.mode)
