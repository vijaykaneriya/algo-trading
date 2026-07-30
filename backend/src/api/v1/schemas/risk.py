"""
api/v1/schemas/risk.py

Pydantic v2 schemas for the Risk Management Engine API.

Step 10.9: RiskConfigResponse/RiskDecisionResponse gained new fields
(additive — every existing field name/type is unchanged, so any caller
that only reads the Step 11 fields keeps working). TradeValidationRequest
gained the same optional instrument/session fields TradeRequest gained
(all default to the Step 11-equivalent value, so an unchanged client
request body still produces an unchanged TradeRequest).
"""

from datetime import date, datetime, time

from pydantic import BaseModel

from src.domain.entities.risk import RiskDecision, RiskLimitsSnapshot, RiskStatus
from src.services.risk_manager_config import RiskManagerConfig


class RiskConfigResponse(BaseModel):
    # Step 11
    max_open_positions: int
    max_daily_loss: float
    max_risk_per_trade_percent: float
    max_quantity: int
    cooldown_minutes: int
    max_daily_trades: int
    trading_hours_start: time
    trading_hours_end: time
    market_open_time: time
    market_close_time: time
    market_trading_days: list[int]
    # Step 10.9
    max_daily_profit: float
    max_drawdown_percent: float
    max_portfolio_exposure_percent: float
    max_capital_allocation_percent: float
    max_open_orders: int
    max_lots: int
    max_capital_per_trade: float
    min_premium: float
    max_premium: float
    allowed_instruments: list[str]
    blocked_instruments: list[str]
    margin_buffer_percent: float
    max_margin_usage_percent: float
    margin_warning_threshold_percent: float
    max_exposure_per_instrument: float
    max_exposure_per_underlying: float
    max_premium_exposure: float
    exposure_warning_threshold_percent: float
    max_consecutive_losses: int
    max_consecutive_wins: int
    intraday_only: bool
    square_off_time: time
    square_off_buffer_minutes: int
    weekly_expiry_trading_allowed: bool
    monthly_expiry_trading_allowed: bool

    @classmethod
    def from_domain(cls, config: RiskManagerConfig) -> "RiskConfigResponse":
        return cls(
            max_open_positions=config.max_open_positions,
            max_daily_loss=config.max_daily_loss,
            max_risk_per_trade_percent=config.max_risk_per_trade_percent,
            max_quantity=config.max_quantity,
            cooldown_minutes=config.cooldown_minutes,
            max_daily_trades=config.max_daily_trades,
            trading_hours_start=config.trading_hours_start,
            trading_hours_end=config.trading_hours_end,
            market_open_time=config.market_open_time,
            market_close_time=config.market_close_time,
            market_trading_days=sorted(config.market_trading_days),
            max_daily_profit=config.max_daily_profit,
            max_drawdown_percent=config.max_drawdown_percent,
            max_portfolio_exposure_percent=config.max_portfolio_exposure_percent,
            max_capital_allocation_percent=config.max_capital_allocation_percent,
            max_open_orders=config.max_open_orders,
            max_lots=config.max_lots,
            max_capital_per_trade=config.max_capital_per_trade,
            min_premium=config.min_premium,
            max_premium=config.max_premium,
            allowed_instruments=sorted(config.allowed_instruments),
            blocked_instruments=sorted(config.blocked_instruments),
            margin_buffer_percent=config.margin_buffer_percent,
            max_margin_usage_percent=config.max_margin_usage_percent,
            margin_warning_threshold_percent=config.margin_warning_threshold_percent,
            max_exposure_per_instrument=config.max_exposure_per_instrument,
            max_exposure_per_underlying=config.max_exposure_per_underlying,
            max_premium_exposure=config.max_premium_exposure,
            exposure_warning_threshold_percent=config.exposure_warning_threshold_percent,
            max_consecutive_losses=config.max_consecutive_losses,
            max_consecutive_wins=config.max_consecutive_wins,
            intraday_only=config.intraday_only,
            square_off_time=config.square_off_time,
            square_off_buffer_minutes=config.square_off_buffer_minutes,
            weekly_expiry_trading_allowed=config.weekly_expiry_trading_allowed,
            monthly_expiry_trading_allowed=config.monthly_expiry_trading_allowed,
        )


class RiskConfigUpdateRequest(BaseModel):
    """All fields optional — POST /risk/config only changes what you send."""

    # Step 11
    max_open_positions: int | None = None
    max_daily_loss: float | None = None
    max_risk_per_trade_percent: float | None = None
    max_quantity: int | None = None
    cooldown_minutes: int | None = None
    max_daily_trades: int | None = None
    trading_hours_start: time | None = None
    trading_hours_end: time | None = None
    market_open_time: time | None = None
    market_close_time: time | None = None
    market_trading_days: list[int] | None = None
    # Step 10.9
    max_daily_profit: float | None = None
    max_drawdown_percent: float | None = None
    max_portfolio_exposure_percent: float | None = None
    max_capital_allocation_percent: float | None = None
    max_open_orders: int | None = None
    max_lots: int | None = None
    max_capital_per_trade: float | None = None
    min_premium: float | None = None
    max_premium: float | None = None
    allowed_instruments: list[str] | None = None
    blocked_instruments: list[str] | None = None
    margin_buffer_percent: float | None = None
    max_margin_usage_percent: float | None = None
    margin_warning_threshold_percent: float | None = None
    max_exposure_per_instrument: float | None = None
    max_exposure_per_underlying: float | None = None
    max_premium_exposure: float | None = None
    exposure_warning_threshold_percent: float | None = None
    max_consecutive_losses: int | None = None
    max_consecutive_wins: int | None = None
    intraday_only: bool | None = None
    square_off_time: time | None = None
    square_off_buffer_minutes: int | None = None
    weekly_expiry_trading_allowed: bool | None = None
    monthly_expiry_trading_allowed: bool | None = None


class RiskStatusResponse(BaseModel):
    market_open: bool
    within_trading_hours: bool
    current_time_ist: time
    violations_recorded: int
    config: RiskConfigResponse


class TradeValidationRequest(BaseModel):
    symbol: str
    quantity: int
    reference_price: float
    stop_loss_percent: float
    strategy_name: str
    signal_timestamp: datetime
    # Step 10.9 — all optional, default to the Step 11-equivalent behavior
    underlying: str = ""
    expiry: date | None = None
    lot_size: int = 1
    is_intraday: bool = True


class RiskRuleEvaluationResponse(BaseModel):
    rule: str
    allowed: bool
    reason: str | None


class RiskDecisionResponse(BaseModel):
    allowed: bool
    rule: str | None
    reason: str | None
    timestamp: datetime
    # Step 10.9
    status: RiskStatus
    rule_results: list[RiskRuleEvaluationResponse]
    risk_score: float
    remaining_daily_loss: float | None
    remaining_daily_trades: int | None
    remaining_margin: float | None
    portfolio_exposure_percent: float | None

    @classmethod
    def from_domain(cls, decision: RiskDecision) -> "RiskDecisionResponse":
        return cls(
            allowed=decision.allowed,
            rule=decision.rule,
            reason=decision.reason,
            timestamp=decision.timestamp,
            status=decision.status,
            rule_results=[
                RiskRuleEvaluationResponse(rule=r.rule, allowed=r.allowed, reason=r.reason)
                for r in decision.rule_results
            ],
            risk_score=decision.risk_score,
            remaining_daily_loss=decision.remaining_daily_loss,
            remaining_daily_trades=decision.remaining_daily_trades,
            remaining_margin=decision.remaining_margin,
            portfolio_exposure_percent=decision.portfolio_exposure_percent,
        )


class RiskHistoryResponse(BaseModel):
    count: int
    history: list[RiskDecisionResponse]


class RiskLimitsResponse(BaseModel):
    remaining_daily_loss: float
    remaining_daily_trades: int
    remaining_open_positions: int
    remaining_margin: float
    portfolio_exposure_percent: float
    consecutive_losses: int
    consecutive_wins: int
    is_stale: bool
    snapshot_timestamp: datetime | None

    @classmethod
    def from_domain(cls, snapshot: RiskLimitsSnapshot) -> "RiskLimitsResponse":
        return cls(
            remaining_daily_loss=snapshot.remaining_daily_loss,
            remaining_daily_trades=snapshot.remaining_daily_trades,
            remaining_open_positions=snapshot.remaining_open_positions,
            remaining_margin=snapshot.remaining_margin,
            portfolio_exposure_percent=snapshot.portfolio_exposure_percent,
            consecutive_losses=snapshot.consecutive_losses,
            consecutive_wins=snapshot.consecutive_wins,
            is_stale=snapshot.is_stale,
            snapshot_timestamp=snapshot.snapshot_timestamp,
        )
