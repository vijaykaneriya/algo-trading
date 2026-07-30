"""
services/risk_manager_config.py

RiskManagerConfig — every limit the RiskRule implementations enforce, in
one mutable object. Built once from Settings (env vars — "read all
values from a configuration file, do not hardcode limits"), then held by
reference by every rule that needs it, so that POST /risk/config mutating
this object's fields in place is immediately visible to all rules without
rebuilding RiskManager.

Deliberately NOT frozen — this is the one config object in the codebase
meant to change at runtime (see api/v1/routes/risk.py: POST /risk/config).

Step 10.9 additions (everything after market_trading_days) all default
to an "effectively disabled" sentinel — a very large max for cap-style
limits, an empty set for allow/block lists, 0/False for opt-in
percentages and flags — so a deployment that never touches the new
POST /risk/config fields sees IDENTICAL behavior to Step 11: every new
rule that reads one of these defaults is a no-op until explicitly
configured otherwise. This is what "extend while preserving backward
compatibility" means at the configuration level, not just the code
level — nothing new activates itself.
"""

from dataclasses import dataclass, field
from datetime import time

_EFFECTIVELY_UNLIMITED = 10**12


@dataclass
class RiskManagerConfig:
    # ── Step 11 (unchanged) ──────────────────────────────────────────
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
    market_trading_days: frozenset[int]  # Mon=0 ... Sun=6, as in datetime.weekday()

    # ── Step 10.9: Portfolio ─────────────────────────────────────────
    max_daily_profit: float = 0.0  # 0 = disabled (a real profit-lock target is always > 0)
    max_drawdown_percent: float = 100.0  # 100 = never trips
    max_portfolio_exposure_percent: float = 100.0
    max_capital_allocation_percent: float = 100.0
    max_open_orders: int = _EFFECTIVELY_UNLIMITED

    # ── Step 10.9: Instrument ────────────────────────────────────────
    max_lots: int = _EFFECTIVELY_UNLIMITED
    max_capital_per_trade: float = _EFFECTIVELY_UNLIMITED
    min_premium: float = 0.0
    max_premium: float = _EFFECTIVELY_UNLIMITED
    allowed_instruments: frozenset[str] = field(default_factory=frozenset)  # empty = allow-list disabled
    blocked_instruments: frozenset[str] = field(default_factory=frozenset)

    # ── Step 10.9: Margin ────────────────────────────────────────────
    margin_buffer_percent: float = 0.0  # 0 = identical to Step 11's exact MarginCheckRule
    max_margin_usage_percent: float = 100.0
    margin_warning_threshold_percent: float = 90.0  # RISK_WARNING/MARGIN_LOW fire above this, still APPROVED

    # ── Step 10.9: Exposure ──────────────────────────────────────────
    max_exposure_per_instrument: float = _EFFECTIVELY_UNLIMITED
    max_exposure_per_underlying: float = _EFFECTIVELY_UNLIMITED
    max_premium_exposure: float = _EFFECTIVELY_UNLIMITED
    exposure_warning_threshold_percent: float = 90.0
    # Reserved, always unset today — see MaxExposureRules docstring for why
    # (per-sector exposure needs sector-mapped instrument data this engine
    # has no input for; spec explicitly marks it "Future ready").
    max_exposure_per_sector: float | None = None

    # ── Step 10.9: Daily limits ──────────────────────────────────────
    max_consecutive_losses: int = _EFFECTIVELY_UNLIMITED
    max_consecutive_wins: int = _EFFECTIVELY_UNLIMITED

    # ── Step 10.9: Trading session ────────────────────────────────────
    intraday_only: bool = False
    square_off_time: time = time(15, 15)
    square_off_buffer_minutes: int = 0  # 0 = disabled
    weekly_expiry_trading_allowed: bool = True
    monthly_expiry_trading_allowed: bool = True

    # ── Step 10.9: Cache / scoring ────────────────────────────────────
    cache_ttl_seconds: float = 300.0
    history_max_size: int = 200
    weight_margin: float = 1.0
    weight_exposure: float = 1.0
    weight_drawdown: float = 1.0
    weight_daily_limits: float = 1.0
    weight_position_count: float = 1.0
