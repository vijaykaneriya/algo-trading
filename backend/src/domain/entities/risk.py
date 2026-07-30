"""
domain/entities/risk.py

Pure entities for the Risk Management Engine (Step 11, extended in Step
10.9). Deliberately independent of domain/entities/order.py (IBroker's
vocabulary) — TradeRequest is RiskManager's own, narrower input shape,
so a future change to how brokers place orders (e.g. DhanBroker growing
product-type/validity fields) never forces a change here.

RiskContext carries the account/portfolio facts RiskManager needs but
must not fetch itself (no IBroker import anywhere in this module or in
services/risk_manager.py) — the caller (a route handler, a future
orchestrator, a test) builds this from whatever account source it has.

Step 10.9 additive changes (every new field has a default and is
appended after the Step 11 fields — no existing call site needs to
change, and every one in this codebase already uses keyword args):
  - TradeRequest gained underlying/expiry/lot_size/is_intraday so the
    new instrument-level and session-level rules (lots, premium bounds,
    allow/block lists, expiry-day, intraday-only) have something to
    check against — Step 11's rules never touched these, so their
    absence never mattered until now.
  - RiskContext gained portfolio/exposure/streak/expiry-day fields the
    new Portfolio/Exposure/Position/Session rules need. All default to
    the "no data supplied" value (0, empty, False) — a caller that
    hasn't been updated to populate them (there are none today besides
    routes/risk.py, which IS updated) still produces a working,
    conservative RiskContext.
  - RuleResult gained `wait`, mirroring DecisionRuleResult (Step 10.8) —
    a failed check normally means REJECTED; `wait=True` means WAIT
    instead. None of the ten Step 11 rules set it, so their behavior is
    byte-for-byte unchanged.
  - RiskDecision gained `status` (the new APPROVED/REJECTED/WAIT
    three-state read), `rule_results` (every rule's outcome, not just
    the first blocking one), `risk_score`, remaining-limit fields, and
    `trade_request` — `allowed`/`rule`/`reason`/`timestamp` are
    untouched, so RiskDecisionResponse.from_domain and every existing
    caller keep working unmodified.
"""

from dataclasses import dataclass, field
from datetime import date, datetime
from enum import Enum


class RiskStatus(str, Enum):
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    WAIT = "WAIT"


@dataclass(frozen=True, slots=True)
class TradeRequest:
    """A proposed trade, as RiskManager needs to see it."""

    symbol: str
    quantity: int
    reference_price: float
    stop_loss_percent: float
    strategy_name: str
    signal_timestamp: datetime   # the candle timestamp the signal came from — for duplicate-signal detection
    requested_at: datetime       # wall-clock time of this validation request — for trading-hours/market-status

    # Step 10.9 additions — instrument/session context the new rules need.
    underlying: str = ""
    expiry: date | None = None
    lot_size: int = 1
    is_intraday: bool = True

    # Position Mark-to-Market Integration additions — pure passthrough (no
    # RiskRule reads these), carried from DecisionResult through to
    # OrderRequest so PositionPriceRouter can later subscribe/match live
    # ticks for the resulting position. See domain/entities/position.py.
    security_id: str | None = None
    exchange_segment: str | None = None


@dataclass(frozen=True, slots=True)
class RiskContext:
    """Account/portfolio snapshot, supplied by the caller — RiskManager never fetches this itself."""

    open_positions_count: int
    available_margin: float
    net_worth: float
    realised_pnl_today: float

    # Step 10.9 additions — all default to "no data supplied," which the
    # corresponding new rule treats as a no-op (see each rule's docstring).
    open_orders_count: int = 0
    open_position_symbols: frozenset[str] = field(default_factory=frozenset)
    open_order_symbols: frozenset[str] = field(default_factory=frozenset)
    blocked_margin: float = 0.0
    total_position_notional: float = 0.0
    total_premium_exposure: float = 0.0
    exposure_per_instrument: dict[str, float] = field(default_factory=dict)
    exposure_per_underlying: dict[str, float] = field(default_factory=dict)
    daily_peak_equity: float = 0.0
    consecutive_losses: int = 0
    consecutive_wins: int = 0
    is_weekly_expiry_day: bool = False
    is_monthly_expiry_day: bool = False


@dataclass(frozen=True, slots=True)
class RuleResult:
    """What one RiskRule.check() call decides."""

    allowed: bool
    reason: str | None = None
    wait: bool = False  # if True and allowed=False, the failure means WAIT rather than REJECTED


@dataclass(frozen=True, slots=True)
class RiskRuleEvaluation:
    """One rule's outcome, as reported in RiskDecision.rule_results (every rule, not just the first failure)."""

    rule: str
    allowed: bool
    reason: str | None = None


@dataclass(frozen=True, slots=True)
class RiskDecision:
    """What RiskManager.validate() returns — the structured result the REST layer serializes directly."""

    allowed: bool
    rule: str | None
    reason: str | None
    timestamp: datetime

    # Step 10.9 additions.
    status: RiskStatus = RiskStatus.REJECTED  # deny-by-default if ever constructed without an explicit status
    rule_results: list[RiskRuleEvaluation] = field(default_factory=list)
    risk_score: float = 0.0
    remaining_daily_loss: float | None = None
    remaining_daily_trades: int | None = None
    remaining_margin: float | None = None
    portfolio_exposure_percent: float | None = None
    trade_request: TradeRequest | None = None


@dataclass(frozen=True, slots=True)
class RiskLimitsSnapshot:
    """
    GET /risk/limits' payload — computed from the config plus the
    RiskContext most recently seen by validate() (RiskCache's "portfolio
    snapshot," see services/risk_cache.py), not a fresh broker call. is_stale
    reports whether that snapshot has aged past the cache's TTL.
    """

    remaining_daily_loss: float
    remaining_daily_trades: int
    remaining_open_positions: int
    remaining_margin: float
    portfolio_exposure_percent: float
    consecutive_losses: int
    consecutive_wins: int
    is_stale: bool
    snapshot_timestamp: datetime | None
