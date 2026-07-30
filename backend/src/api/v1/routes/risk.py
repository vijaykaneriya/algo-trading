"""
api/v1/routes/risk.py

Risk Management Engine endpoints (development / testing).

Prefix: /api/v1/risk (registered in app.py)

POST /risk/validate builds a RiskContext from the currently active broker
(via BrokerDep) and, since Step 10.9, the Market Context Engine's current
expiry-day read (via MarketContextEngineDep, read-only — get_current()
only) — that composition happens HERE, in the route, exactly as it did
in Step 11; RiskManager's own code still never imports IBroker or any
other engine.

Step 10.9 enrichment: daily peak equity and today's consecutive win/loss
streak are the two RiskContext fields nothing else in this codebase
already tracks, so this route computes them itself — peak equity from a
simple day-scoped module-level tracker (mirrors the "roll day if needed"
pattern every daily-scoped RiskRule already uses), streaks from
IBroker.get_trades() (existing, unmodified method), and per-instrument/
per-underlying exposure from IBroker.get_open_positions() (also
unmodified). "Underlying" for an existing open position is derived from
its symbol via _underlying_of() — a best-effort parse of this system's
own trading_symbol format ("{underlying}-{expiry}-{strike}-{type}",
Step 10.5), since Position itself carries no separate underlying field.

Since Step 14 (Persistence Layer), every decision (allowed or rejected)
is also persisted (PersistenceService.record_risk_event, which also
writes an audit-log row for rejections) — unchanged, additive to this
route only, not to RiskManager.

Step 14.1 (Trading Orchestrator) change: the RiskContext-building logic
that used to live inline here (~35 lines: exposure aggregation, streak
counting, daily peak equity, expiry-day lookup) moved to
services/risk_context_builder.py verbatim, since the orchestrator's
opt-in Decision -> Risk event routing needs the exact same construction
and duplicating it inline would violate "Do NOT duplicate business
logic." This route is now just its caller — behavior is unchanged.
"""

from datetime import datetime, timezone

from fastapi import APIRouter

from src.api.dependencies.broker import BrokerDep
from src.api.dependencies.context import MarketContextEngineDep
from src.api.dependencies.database import PersistenceServiceDep
from src.api.dependencies.risk import RiskConfigDep, RiskManagerDep
from src.api.v1.schemas.risk import (
    RiskConfigResponse,
    RiskConfigUpdateRequest,
    RiskDecisionResponse,
    RiskHistoryResponse,
    RiskLimitsResponse,
    RiskStatusResponse,
    TradeValidationRequest,
)
from src.domain.entities.risk import TradeRequest
from src.services.risk_context_builder import build_risk_context, underlying_of
from src.services.risk_rules._time_utils import ist_time_and_weekday

router = APIRouter(prefix="/risk", tags=["Risk Management Engine (Dev Testing)"])


@router.get("/config", response_model=RiskConfigResponse, summary="Get the current risk configuration")
async def get_config(config: RiskConfigDep) -> RiskConfigResponse:
    return RiskConfigResponse.from_domain(config)


@router.post(
    "/config",
    response_model=RiskConfigResponse,
    summary="Update the risk configuration",
    description="Only the fields you send are changed. Mutates the shared config in place — every rule sees the update immediately.",
)
async def update_config(request: RiskConfigUpdateRequest, config: RiskConfigDep) -> RiskConfigResponse:
    updates = request.model_dump(exclude_unset=True)
    for field, value in updates.items():
        if field == "market_trading_days":
            setattr(config, field, frozenset(value))
        elif field in ("allowed_instruments", "blocked_instruments"):
            setattr(config, field, frozenset(value))
        else:
            setattr(config, field, value)
    return RiskConfigResponse.from_domain(config)


@router.get("/status", response_model=RiskStatusResponse, summary="Get current risk-engine status")
async def get_status(config: RiskConfigDep, risk_manager: RiskManagerDep) -> RiskStatusResponse:
    now = datetime.now(timezone.utc)
    current_time, weekday = ist_time_and_weekday(now)
    market_open = weekday in config.market_trading_days and config.market_open_time <= current_time <= config.market_close_time
    within_hours = config.trading_hours_start <= current_time <= config.trading_hours_end
    return RiskStatusResponse(
        market_open=market_open,
        within_trading_hours=within_hours,
        current_time_ist=current_time,
        violations_recorded=len(risk_manager.get_violations()),
        config=RiskConfigResponse.from_domain(config),
    )


@router.post(
    "/validate",
    response_model=RiskDecisionResponse,
    summary="Validate a proposed trade against every registered risk rule",
    description=(
        "Not a dry run — an approved request fires each rule's internal "
        "bookkeeping (daily trade counter, duplicate-signal cache) exactly "
        "as it would in the real Decision -> Risk -> Order Execution flow."
    ),
)
async def validate_trade(
    request: TradeValidationRequest,
    broker: BrokerDep,
    risk_manager: RiskManagerDep,
    context_engine: MarketContextEngineDep,
    persistence: PersistenceServiceDep,
) -> RiskDecisionResponse:
    now = datetime.now(timezone.utc)
    context = await build_risk_context(broker, context_engine)

    trade_request = TradeRequest(
        symbol=request.symbol,
        quantity=request.quantity,
        reference_price=request.reference_price,
        stop_loss_percent=request.stop_loss_percent,
        strategy_name=request.strategy_name,
        signal_timestamp=request.signal_timestamp,
        requested_at=now,
        underlying=request.underlying or underlying_of(request.symbol),
        expiry=request.expiry,
        lot_size=request.lot_size,
        is_intraday=request.is_intraday,
    )

    decision = await risk_manager.validate(trade_request, context)
    await persistence.record_risk_event(decision, symbol=request.symbol, strategy_name=request.strategy_name)
    return RiskDecisionResponse.from_domain(decision)


@router.get("/violations", response_model=list[RiskDecisionResponse], summary="Get every rejection ever issued")
async def get_violations(risk_manager: RiskManagerDep) -> list[RiskDecisionResponse]:
    return [RiskDecisionResponse.from_domain(v) for v in risk_manager.get_violations()]


@router.get(
    "/limits",
    summary="Get remaining daily/margin/exposure headroom as of the most recent validate() call",
)
async def get_limits(risk_manager: RiskManagerDep) -> RiskLimitsResponse | dict:
    snapshot = risk_manager.get_current_limits()
    if snapshot is None:
        return {"limits": None}
    return RiskLimitsResponse.from_domain(snapshot)


@router.get("/history", response_model=RiskHistoryResponse, summary="Get recent risk decisions (approvals and rejections)")
async def get_history(risk_manager: RiskManagerDep, limit: int = 20) -> RiskHistoryResponse:
    history = risk_manager.get_history(limit)
    return RiskHistoryResponse(count=len(history), history=[RiskDecisionResponse.from_domain(d) for d in history])
