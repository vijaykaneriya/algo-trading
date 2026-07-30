"""
services/risk_context_builder.py

Step 14 (Trading Orchestrator) extraction — this is a pure move, not new
logic. Every line here previously lived inline inside
api/v1/routes/risk.py::validate_trade (unchanged, byte-for-byte, since
Step 10.9). It's being extracted because the Trading Orchestrator's
opt-in Decision -> Risk event-routing (see
services/trading_orchestrator.py) needs to build the exact same
RiskContext the REST route builds — duplicating ~35 lines of exposure/
streak/peak-equity computation inline in the orchestrator would violate
this step's own "Do NOT duplicate business logic" instruction. The route
now calls this function too (api/v1/routes/risk.py), so there is exactly
one implementation, used by both callers.

RiskManager itself is untouched — it still never imports IBroker or any
other engine; this module is the caller-side composition, exactly as it
was when it lived in the route.
"""

from datetime import date, datetime, timezone

from src.domain.entities.expiry_context import ExpiryContextType
from src.domain.entities.order import OrderStatus
from src.domain.entities.risk import RiskContext
from src.domain.entities.trade import Trade
from src.domain.interfaces.broker import IBroker
from src.services.market_context_engine import MarketContextEngine

_PENDING_ORDER_STATUSES = frozenset({OrderStatus.PENDING, OrderStatus.OPEN, OrderStatus.PARTIALLY_FILLED})

# Day-scoped peak-equity tracker — same module-level-state pattern every
# api/dependencies/*.py singleton already uses; small enough not to need
# its own class. Moved verbatim from routes/risk.py.
_daily_peak_equity = 0.0
_peak_date: date | None = None


def _update_daily_peak(net_worth: float, now: datetime) -> float:
    global _daily_peak_equity, _peak_date
    today = now.date()
    if _peak_date != today:
        _peak_date = today
        _daily_peak_equity = net_worth
    else:
        _daily_peak_equity = max(_daily_peak_equity, net_worth)
    return _daily_peak_equity


def _consecutive_streak(trades: list[Trade], now: datetime) -> tuple[int, int]:
    """Returns (consecutive_losses, consecutive_wins) counted back from today's most recent trade."""
    today = now.date()
    todays = sorted((t for t in trades if t.exit_time.date() == today), key=lambda t: t.exit_time, reverse=True)

    losses = 0
    for trade in todays:
        if trade.net_pnl >= 0:
            break
        losses += 1

    wins = 0
    for trade in todays:
        if trade.net_pnl <= 0:
            break
        wins += 1

    return losses, wins


def underlying_of(symbol: str) -> str:
    """Best-effort: this system's trading_symbols are '{underlying}-{expiry}-{strike}-{type}' (Step 10.5)."""
    return symbol.split("-")[0] if "-" in symbol else symbol


async def build_risk_context(broker: IBroker, context_engine: MarketContextEngine) -> RiskContext:
    wallet = await broker.get_wallet()
    open_positions = await broker.get_open_positions()
    open_orders = await broker.get_orders()
    trades = await broker.get_trades()

    now = datetime.now(timezone.utc)

    open_position_symbols = frozenset(p.symbol for p in open_positions)
    pending_orders = [o for o in open_orders if o.status in _PENDING_ORDER_STATUSES]
    open_order_symbols = frozenset(o.symbol for o in pending_orders)

    total_position_notional = sum(p.current_price * p.quantity for p in open_positions)
    total_premium_exposure = sum(p.entry_price * p.quantity for p in open_positions)
    exposure_per_instrument: dict[str, float] = {}
    exposure_per_underlying: dict[str, float] = {}
    for position in open_positions:
        notional = position.current_price * position.quantity
        exposure_per_instrument[position.symbol] = exposure_per_instrument.get(position.symbol, 0.0) + notional
        underlying = underlying_of(position.symbol)
        exposure_per_underlying[underlying] = exposure_per_underlying.get(underlying, 0.0) + notional

    consecutive_losses, consecutive_wins = _consecutive_streak(trades, now)
    daily_peak_equity = _update_daily_peak(wallet.net_worth, now)

    context_snapshot = context_engine.get_current()
    is_weekly_expiry = is_monthly_expiry = False
    if context_snapshot is not None:
        is_weekly_expiry = context_snapshot.expiry_context.expiry_type == ExpiryContextType.WEEKLY_EXPIRY
        is_monthly_expiry = context_snapshot.expiry_context.expiry_type == ExpiryContextType.MONTHLY_EXPIRY

    return RiskContext(
        open_positions_count=len(open_positions),
        available_margin=wallet.available_margin,
        net_worth=wallet.net_worth,
        realised_pnl_today=wallet.realised_profit,
        open_orders_count=len(pending_orders),
        open_position_symbols=open_position_symbols,
        open_order_symbols=open_order_symbols,
        blocked_margin=wallet.blocked_margin,
        total_position_notional=total_position_notional,
        total_premium_exposure=total_premium_exposure,
        exposure_per_instrument=exposure_per_instrument,
        exposure_per_underlying=exposure_per_underlying,
        daily_peak_equity=daily_peak_equity,
        consecutive_losses=consecutive_losses,
        consecutive_wins=consecutive_wins,
        is_weekly_expiry_day=is_weekly_expiry,
        is_monthly_expiry_day=is_monthly_expiry,
    )
