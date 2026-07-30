"""
api/dependencies/risk.py

FastAPI dependency providers for the Risk Management Engine.

Why a module-level singleton, same as SignalEngine (Step 9) and the
broker registry (Step 10)?
  RiskManager's rules carry real state — cooldown timers, the daily trade
  counter, the duplicate-signal cache, the violations log. Rebuilding it
  per request would make "cooldown after a loss" and "20 trades per day"
  meaningless: every request would look like the account's first ever
  trade. The shared RiskManagerConfig object (also a singleton) is what
  makes POST /risk/config change live rule behavior immediately, since
  every rule holds a reference to the same mutable config, not a copy.

Step 10.9: registration order is still priority order for RiskManager's
"first blocking reason" reporting (rules no longer short-circuit
internally, but `.rule`/`.reason` still reflect the first one in this
list that fails — see RiskManager's own docstring). New rules are
appended in spec pipeline order (Portfolio -> Instrument -> Margin ->
Exposure -> Session -> Daily/Position) AFTER every Step 11 rule, so a
request that would have failed a Step 11 rule reports the EXACT SAME
`.rule`/`.reason` it did before this step — zero behavior change for
any request the old rule set already caught.
"""

from datetime import time
from typing import Annotated

from fastapi import Depends

from src.core.config import Settings, get_settings
from src.domain.interfaces.risk_manager import IRiskManager
from src.services.risk_cache import RiskCache
from src.services.risk_manager import RiskManager
from src.services.risk_manager_config import RiskManagerConfig
from src.services.risk_publisher import RiskPublisher
from src.services.risk_scorer import RiskScorer
from src.services.risk_rules.duplicate_signal_rule import DuplicateSignalRule
from src.services.risk_rules.exposure_rules import (
    MaxExposurePerInstrumentRule,
    MaxExposurePerUnderlyingRule,
    MaxPremiumExposureRule,
)
from src.services.risk_rules.instrument_rules import (
    InstrumentAllowBlockRule,
    MaxCapitalPerTradeRule,
    MaxLotsRule,
    PremiumBoundsRule,
)
from src.services.risk_rules.margin_rules import MarginBufferRule, MarginUsagePercentRule
from src.services.risk_rules.portfolio_rules import (
    MarginCheckRule,
    MaxCapitalAllocationRule,
    MaxDailyLossRule,
    MaxDailyProfitLockRule,
    MaxDrawdownRule,
    MaxOpenOrdersRule,
    MaxOpenPositionsRule,
    MaxPortfolioExposureRule,
)
from src.services.risk_rules.position_rules import DuplicatePositionRule, PendingOrderRule
from src.services.risk_rules.streak_rules import MaxConsecutiveLossesRule, MaxConsecutiveWinsRule
from src.services.risk_rules.timing_rules import (
    CooldownRule,
    DailyTradeLimitRule,
    ExpiryDayRule,
    IntradayOnlyRule,
    MarketStatusRule,
    SquareOffWindowRule,
    TradingHoursRule,
)
from src.services.risk_rules.trade_size_rules import MaxQuantityRule, MaxRiskPerTradeRule


def _parse_hhmm(value: str) -> time:
    hour, minute = value.split(":")
    return time(hour=int(hour), minute=int(minute))


def _parse_csv_set(value: str) -> frozenset[str]:
    return frozenset(s.strip() for s in value.split(",") if s.strip())


def _build_config(settings: Settings) -> RiskManagerConfig:
    return RiskManagerConfig(
        # Step 11 (unchanged)
        max_open_positions=settings.risk_max_open_positions,
        max_daily_loss=settings.risk_max_daily_loss,
        max_risk_per_trade_percent=settings.risk_max_risk_per_trade_percent,
        max_quantity=settings.risk_max_quantity,
        cooldown_minutes=settings.risk_cooldown_minutes,
        max_daily_trades=settings.risk_max_daily_trades,
        trading_hours_start=_parse_hhmm(settings.risk_trading_hours_start),
        trading_hours_end=_parse_hhmm(settings.risk_trading_hours_end),
        market_open_time=_parse_hhmm(settings.risk_market_open_time),
        market_close_time=_parse_hhmm(settings.risk_market_close_time),
        market_trading_days=frozenset({0, 1, 2, 3, 4}),  # Mon-Fri
        # Step 10.9
        max_daily_profit=settings.risk_max_daily_profit,
        max_drawdown_percent=settings.risk_max_drawdown_percent,
        max_portfolio_exposure_percent=settings.risk_max_portfolio_exposure_percent,
        max_capital_allocation_percent=settings.risk_max_capital_allocation_percent,
        max_open_orders=settings.risk_max_open_orders,
        max_lots=settings.risk_max_lots,
        max_capital_per_trade=settings.risk_max_capital_per_trade,
        min_premium=settings.risk_min_premium,
        max_premium=settings.risk_max_premium,
        allowed_instruments=_parse_csv_set(settings.risk_allowed_instruments),
        blocked_instruments=_parse_csv_set(settings.risk_blocked_instruments),
        margin_buffer_percent=settings.risk_margin_buffer_percent,
        max_margin_usage_percent=settings.risk_max_margin_usage_percent,
        margin_warning_threshold_percent=settings.risk_margin_warning_threshold_percent,
        max_exposure_per_instrument=settings.risk_max_exposure_per_instrument,
        max_exposure_per_underlying=settings.risk_max_exposure_per_underlying,
        max_premium_exposure=settings.risk_max_premium_exposure,
        exposure_warning_threshold_percent=settings.risk_exposure_warning_threshold_percent,
        max_consecutive_losses=settings.risk_max_consecutive_losses,
        max_consecutive_wins=settings.risk_max_consecutive_wins,
        intraday_only=settings.risk_intraday_only,
        square_off_time=_parse_hhmm(settings.risk_square_off_time),
        square_off_buffer_minutes=settings.risk_square_off_buffer_minutes,
        weekly_expiry_trading_allowed=settings.risk_weekly_expiry_trading_allowed,
        monthly_expiry_trading_allowed=settings.risk_monthly_expiry_trading_allowed,
        cache_ttl_seconds=settings.risk_cache_ttl_seconds,
        history_max_size=settings.risk_history_max_size,
        weight_margin=settings.risk_weight_margin,
        weight_exposure=settings.risk_weight_exposure,
        weight_drawdown=settings.risk_weight_drawdown,
        weight_daily_limits=settings.risk_weight_daily_limits,
        weight_position_count=settings.risk_weight_position_count,
    )


_config = _build_config(get_settings())
_cache = RiskCache(_config.cache_ttl_seconds, _config.history_max_size)

# Registration order = priority order for RiskManager's "first blocking
# reason" reporting. Every Step 11 rule stays in its original relative
# position; every Step 10.9 rule is appended after, grouped by the
# spec's own pipeline stage order (Portfolio -> Instrument -> Margin ->
# Exposure -> Position -> Session/Daily) — see this module's docstring.
_risk_manager = RiskManager(
    rules=[
        # Step 11 (unchanged)
        MarketStatusRule(_config),
        TradingHoursRule(_config),
        DuplicateSignalRule(),
        MaxOpenPositionsRule(_config),
        MaxDailyLossRule(_config),
        CooldownRule(_config),
        DailyTradeLimitRule(_config),
        MaxQuantityRule(_config),
        MaxRiskPerTradeRule(_config),
        MarginCheckRule(),
        # Step 10.9 — Portfolio
        MaxDailyProfitLockRule(_config),
        MaxDrawdownRule(_config),
        MaxPortfolioExposureRule(_config),
        MaxCapitalAllocationRule(_config),
        MaxOpenOrdersRule(_config),
        # Step 10.9 — Instrument
        MaxLotsRule(_config),
        MaxCapitalPerTradeRule(_config),
        PremiumBoundsRule(_config),
        InstrumentAllowBlockRule(_config),
        # Step 10.9 — Margin
        MarginBufferRule(_config),
        MarginUsagePercentRule(_config),
        # Step 10.9 — Exposure
        MaxExposurePerInstrumentRule(_config),
        MaxExposurePerUnderlyingRule(_config),
        MaxPremiumExposureRule(_config),
        # Step 10.9 — Position
        DuplicatePositionRule(),
        PendingOrderRule(),
        # Step 10.9 — Daily limits
        MaxConsecutiveLossesRule(_config),
        MaxConsecutiveWinsRule(_config),
        # Step 10.9 — Trading session
        ExpiryDayRule(_config),
        IntradayOnlyRule(_config),
        SquareOffWindowRule(_config),
    ],
    config=_config,
    cache=_cache,
    scorer=RiskScorer(),
    publisher=RiskPublisher(),
)


def get_risk_config() -> RiskManagerConfig:
    return _config


def get_risk_cache() -> RiskCache:
    return _cache


def get_risk_manager() -> IRiskManager:
    return _risk_manager


RiskConfigDep = Annotated[RiskManagerConfig, Depends(get_risk_config)]
RiskCacheDep = Annotated[RiskCache, Depends(get_risk_cache)]
RiskManagerDep = Annotated[IRiskManager, Depends(get_risk_manager)]
