"""
core/config.py

Application-wide configuration.

All values are read from environment variables (via a .env file).
No secrets are ever hardcoded here.

pydantic-settings automatically reads from .env and validates types.
"""

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Central settings object — the single source of truth for all configuration.

    `lru_cache` on `get_settings()` ensures this is only instantiated once
    per process, making it safe and efficient for both runtime and testing.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # ── Application ───────────────────────────────────────────────
    app_env: Literal["development", "staging", "production"] = "development"
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    app_debug: bool = False

    # ── CORS ──────────────────────────────────────────────────────
    # Stored as a plain string in .env (comma-separated).
    # Parsed into a list by the property below.
    # Using str avoids pydantic-settings 2.14+ trying to JSON-parse it first.
    cors_origins_str: str = "http://localhost:4200"

    # ── Authentication (Step 15) ────────────────────────────────────
    # No default, same as dhan_client_id/dhan_access_token below — a
    # secret this sensitive must never silently fall back to a value
    # every clone of this repo shares. Generate one with:
    #   python -c "import secrets; print(secrets.token_urlsafe(64))"
    jwt_secret_key: str
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 30

    # ── Dhan REST API (Option A — Access Token) ───────────────────
    # Obtain from: web.dhan.co → My Profile → Access DhanHQ APIs
    # Tokens are valid for 24 hours and must be renewed manually.
    dhan_client_id: str
    dhan_access_token: str
    dhan_base_url: str = "https://api.dhan.co/v2"
    dhan_timeout: float = 30.0  # seconds for HTTP requests to Dhan

    # ── Dhan WebSocket (Live Market Feed) ─────────────────────────
    # Confirmed URL format from official docs:
    # wss://api-feed.dhan.co?version=2&token=JWT&clientId=ID&authType=2
    # Source: https://dhanhq.co/docs/v2/live-market-feed/#establishing-connection
    websocket_url: str = "wss://api-feed.dhan.co"
    websocket_reconnect_max_attempts: int = 10
    websocket_reconnect_base_delay: float = 1.0   # seconds (doubled each retry)
    websocket_reconnect_max_delay: float = 60.0   # cap for exponential backoff

    # ── Historical Data (retry policy for HistoricalDataService) ──
    historical_data_retry_max_attempts: int = 3
    historical_data_retry_base_delay: float = 1.0   # seconds (doubled each retry)
    historical_data_retry_max_delay: float = 10.0   # cap for exponential backoff

    # ── Trading / Broker ───────────────────────────────────────────
    # PAPER today. Switching to LIVE requires a DhanBroker implementation
    # of IBroker to exist (it doesn't yet — see domain/interfaces/broker.py)
    # and this value to change; nothing else in TradingEngine changes.
    trading_mode: Literal["PAPER", "LIVE"] = "PAPER"
    initial_virtual_capital: float = 100_000.0
    brokerage_per_order: float = 20.0

    # ── Risk Management (read by TradingEngine + PaperBroker) ─────
    default_quantity: int = 75
    default_stop_loss_percent: float = 20.0
    default_target_percent: float = 40.0
    default_trailing_stop_percent: float = 10.0
    max_daily_loss: float = 5_000.0
    max_open_trades: int = 3
    max_risk_per_trade_percent: float = 2.0

    # ── Risk Management Engine (RiskManager — independent of PaperBroker's
    # own checks above; see services/risk_manager_config.py) ─────
    risk_max_open_positions: int = 3
    risk_max_daily_loss: float = 5_000.0
    risk_max_risk_per_trade_percent: float = 2.0
    risk_max_quantity: int = 900
    risk_cooldown_minutes: int = 15
    risk_max_daily_trades: int = 20
    risk_trading_hours_start: str = "09:20"   # HH:MM, IST
    risk_trading_hours_end: str = "15:15"     # HH:MM, IST
    risk_market_open_time: str = "09:15"      # HH:MM, IST
    risk_market_close_time: str = "15:30"     # HH:MM, IST

    # ── Risk Management Engine extensions (Step 10.9) — every default
    # below is the "effectively disabled" sentinel documented in
    # RiskManagerConfig, so extending this engine changes nothing until
    # an operator explicitly sets a new value via POST /risk/config. ──
    risk_max_daily_profit: float = 0.0
    risk_max_drawdown_percent: float = 100.0
    risk_max_portfolio_exposure_percent: float = 100.0
    risk_max_capital_allocation_percent: float = 100.0
    risk_max_open_orders: int = 10**12
    risk_max_lots: int = 10**12
    risk_max_capital_per_trade: float = 10**12
    risk_min_premium: float = 0.0
    risk_max_premium: float = 10**12
    risk_allowed_instruments: str = ""   # comma-separated symbols/underlyings; empty = allow-list disabled
    risk_blocked_instruments: str = ""   # comma-separated symbols/underlyings
    risk_margin_buffer_percent: float = 0.0
    risk_max_margin_usage_percent: float = 100.0
    risk_margin_warning_threshold_percent: float = 90.0
    risk_max_exposure_per_instrument: float = 10**12
    risk_max_exposure_per_underlying: float = 10**12
    risk_max_premium_exposure: float = 10**12
    risk_exposure_warning_threshold_percent: float = 90.0
    risk_max_consecutive_losses: int = 10**12
    risk_max_consecutive_wins: int = 10**12
    risk_intraday_only: bool = False
    risk_square_off_time: str = "15:15"       # HH:MM, IST
    risk_square_off_buffer_minutes: int = 0
    risk_weekly_expiry_trading_allowed: bool = True
    risk_monthly_expiry_trading_allowed: bool = True
    risk_cache_ttl_seconds: float = 300.0
    risk_history_max_size: int = 200
    risk_weight_margin: float = 1.0
    risk_weight_exposure: float = 1.0
    risk_weight_drawdown: float = 1.0
    risk_weight_daily_limits: float = 1.0
    risk_weight_position_count: float = 1.0

    # ── DhanBroker (LIVE trading — see services/brokers/dhan_broker.py) ──
    # dry_run defaults to True DELIBERATELY: TRADING_MODE=LIVE alone must
    # never be sufficient to place a real order. Both this AND dry_run
    # must be explicitly turned off before any order reaches the exchange.
    dhan_broker_dry_run: bool = True
    dhan_broker_product_type: str = "INTRADAY"   # CNC | INTRADAY | MARGIN | MTF | CO | BO
    dhan_broker_max_order_quantity: int = 900
    dhan_broker_order_timeout: float = 10.0
    dhan_broker_get_retry_max_attempts: int = 3   # read-only calls only — see DhanService.place_order docstring

    # ── Trade Management Engine ───────────────────────────────────
    tme_initial_stop_loss_percent: float = 20.0
    tme_initial_target_percent: float = 40.0
    tme_initial_trailing_stop_percent: float = 10.0
    tme_breakeven_trigger_percent: float = 15.0   # 0 disables break-even
    tme_partial_exit_trigger_percent: float = 20.0
    tme_partial_exit_percent: float = 50.0        # used only if tme_partial_exit_quantity is 0
    tme_partial_exit_quantity: int = 0            # absolute override; 0 = use percent instead
    tme_market_close_exit_time: str = "15:20"     # HH:MM, IST
    tme_max_trade_duration_minutes: int = 0       # 0 = unlimited
    tme_sync_interval_seconds: float = 30.0
    tme_monitor_poll_interval_seconds: float = 2.0
    # Step 13 enhancement additions — all additive, defaults preserve prior behavior
    tme_multi_target_percents: str = "33,66,100"          # comma-separated % above entry, ascending
    tme_multi_target_exit_percents: str = "33,33,34"      # comma-separated % of original_quantity per rung
    tme_risk_reward_ratio: float = 2.0
    tme_time_based_target_min_percent: float = 5.0
    tme_mtm_update_interval_seconds: float = 5.0
    tme_archive_after_seconds: float = 3600.0
    tme_archive_interval_seconds: float = 0.0             # 0 = archival disabled (opt-in)

    # ── Database (PostgreSQL persistence layer) ────────────────────
    # asyncpg is the runtime driver; Alembic migrations also run async
    # (see backend/alembic/env.py) so no separate sync driver is needed.
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/algo_trading"
    database_pool_size: int = 5
    database_max_overflow: int = 10
    database_echo: bool = False
    database_backup_dir: str = "./backups"

    # ── Instrument Selection Engine (Step 10.5) ────────────────────
    # NIFTY only today; switching to BANKNIFTY/FINNIFTY/SENSEX/etc. later
    # is exactly these seven values changing — no code change required.
    instrument_underlying_symbol: str = "NIFTY"
    instrument_underlying_scrip: int = 13
    instrument_underlying_segment: str = "IDX_I"
    instrument_option_exchange_segment: str = "NSE_FNO"
    instrument_strike_interval: float = 50.0
    instrument_monitor_range: int = 3
    instrument_enable_ce: bool = True
    instrument_enable_pe: bool = True
    instrument_default_lot_size: int = 75
    instrument_default_tick_size: float = 0.05
    instrument_watchlist_refresh_interval_seconds: float = 30.0
    instrument_spot_refresh_interval_seconds: float = 5.0
    instrument_max_instruments: int = 20
    instrument_min_premium: float = 0.0
    instrument_max_premium: float = 100000.0
    instrument_auto_expiry_switch: bool = True
    instrument_auto_atm_shift: bool = True
    instrument_expiry_cache_ttl_seconds: float = 3600.0
    instrument_option_chain_cache_ttl_seconds: float = 10.0

    # ── Instrument Selection & Option Resolution Framework ─────────
    # How many strike intervals "Deep ITM"/"Deep OTM" means, for
    # StrikeSelector — not hardcoded, since how deep counts as "deep" is
    # a business judgment call, not a fixed fact.
    instrument_deep_itm_otm_strike_count: int = 5

    # ── Market Scanner (Step 10.6) ──────────────────────────────────
    scanner_min_premium: float = 50.0
    scanner_max_premium: float = 300.0
    scanner_min_volume: int = 1000
    scanner_enable_volume_filter: bool = True
    scanner_enable_liquidity_filter: bool = True
    scanner_min_liquidity_score: float = 0.0
    scanner_max_spread_percent: float = 5.0
    scanner_enable_spread_filter: bool = True
    scanner_no_movement_duration_seconds: float = 120.0
    scanner_price_spike_percent: float = 20.0
    scanner_max_data_age_seconds: float = 30.0
    scanner_max_candidates: int = 10
    scanner_interval_seconds: float = 15.0
    scanner_score_cache_ttl_seconds: float = 5.0
    scanner_weight_liquidity: float = 1.0
    scanner_weight_volume: float = 1.0
    scanner_weight_premium_quality: float = 1.0
    scanner_weight_spread: float = 1.0
    scanner_weight_price_stability: float = 1.0
    scanner_weight_freshness: float = 1.0
    scanner_weight_atm_proximity: float = 1.0

    # ── Market Context Engine (Step 10.7) ───────────────────────────
    context_underlying_symbol: str = "NIFTY"
    context_underlying_security_id: str = "13"
    context_underlying_exchange: str = "IDX_I"
    context_candle_interval: str = "15m"
    context_lookback_days: int = 5

    context_market_open_time: str = "09:15"      # HH:MM, IST
    context_market_close_time: str = "15:30"     # HH:MM, IST
    context_pre_open_start_time: str = "09:00"   # HH:MM, IST
    context_opening_session_minutes: int = 15
    context_mid_session_start_time: str = "11:30"    # HH:MM, IST
    context_afternoon_session_start_time: str = "13:00"  # HH:MM, IST
    context_closing_session_minutes: int = 15
    context_post_market_end_time: str = "16:00"  # HH:MM, IST

    context_trading_blocked_open_minutes: int = 5
    context_trading_blocked_close_minutes: int = 10
    context_trading_caution_open_minutes: int = 10
    context_trading_caution_close_minutes: int = 5
    context_lunch_break_enabled: bool = False
    context_lunch_start_time: str = "12:00"   # HH:MM, IST
    context_lunch_end_time: str = "13:00"     # HH:MM, IST

    context_trend_fast_ema_period: int = 9
    context_trend_slow_ema_period: int = 21
    context_trend_strong_threshold_percent: float = 0.5
    context_trend_sideways_threshold_percent: float = 0.15

    context_volatility_atr_period: int = 14
    context_volatility_very_low_max_percent: float = 0.15
    context_volatility_low_max_percent: float = 0.35
    context_volatility_normal_max_percent: float = 0.7
    context_volatility_high_max_percent: float = 1.2

    context_momentum_roc_period: int = 10
    context_momentum_strong_bullish_min_percent: float = 1.0
    context_momentum_bullish_min_percent: float = 0.3
    context_momentum_bearish_max_percent: float = -0.3
    context_momentum_strong_bearish_max_percent: float = -1.0

    context_health_range_lookback: int = 20
    context_health_range_expansion_multiplier: float = 1.5
    context_health_range_contraction_multiplier: float = 0.5
    context_health_volume_lookback: int = 20
    context_health_volume_high_multiplier: float = 1.5
    context_health_volume_low_multiplier: float = 0.5
    context_health_gap_significant_percent: float = 0.3
    context_health_gap_score_divisor: float = 2.0
    context_health_stability_lookback: int = 5
    context_health_stability_max_stdev_percent: float = 0.3

    context_weight_trend: float = 1.0
    context_weight_volatility: float = 1.0
    context_weight_momentum: float = 1.0
    context_weight_health: float = 1.0
    context_weight_trading_window: float = 1.0

    context_score_poor_max: float = 30.0
    context_score_average_max: float = 60.0
    context_score_good_max: float = 80.0
    context_status_favorable_min_score: float = 65.0
    context_status_unfavorable_max_score: float = 35.0

    context_snapshot_cache_ttl_seconds: float = 30.0
    context_candle_cache_ttl_seconds: float = 60.0
    context_history_max_size: int = 100
    context_interval_seconds: float = 30.0

    # ── Decision Engine (Step 10.8) ──────────────────────────────────
    decision_min_confidence_score: float = 60.0
    decision_cooldown_seconds: float = 300.0
    decision_duplicate_window_seconds: float = 60.0
    decision_allowed_sessions: str = "OPENING,MORNING,MID_SESSION,AFTERNOON,CLOSING"  # comma-separated MarketSession values
    decision_max_pending_decisions: int = 10
    decision_stale_data_max_age_seconds: float = 30.0
    decision_cache_ttl_seconds: float = 300.0
    decision_history_max_size: int = 100
    decision_weight_strategy_confidence: float = 1.0
    decision_weight_scanner_score: float = 1.0
    decision_weight_context_score: float = 1.0
    decision_weight_data_freshness: float = 1.0

    # ── Order Execution Engine (Step 12) ─────────────────────────────
    # No "default broker" here deliberately — broker selection is already
    # TRADING_MODE (see api/dependencies/broker.py); duplicating it here
    # would recreate the exact "two parallel configs" problem this step
    # was told to avoid.
    execution_retry_count: int = 2
    execution_retry_delay_seconds: float = 1.0
    execution_timeout_seconds: float = 60.0
    execution_polling_interval_seconds: float = 3.0
    execution_history_max_size: int = 200

    # ── Strategy Management (frontend Step 8) — defaults applied to a
    # strategy's config the first time it's registered/seen; every field
    # is then operator-editable per-strategy via PATCH /strategies/{name}/config ──
    strategy_default_priority: int = 0
    strategy_default_max_positions: int = 1
    strategy_default_max_trades_per_day: int = 5
    strategy_default_trading_session: str = "ANY"
    strategy_default_risk_profile: str = "STANDARD"
    strategy_default_cooldown_seconds: int = 300
    strategy_default_execution_mode: str = "PAPER"

    @property
    def cors_origins(self) -> list[str]:
        """Parse CORS_ORIGINS_STR from .env into a list."""
        return [origin.strip() for origin in self.cors_origins_str.split(",")]

    @property
    def dhan_websocket_url(self) -> str:
        """
        Build the fully-qualified Dhan WebSocket URL with auth query params.

        Format confirmed from docs:
          wss://api-feed.dhan.co?version=2&token=JWT&clientId=ID&authType=2
        """
        return (
            f"{self.websocket_url}"
            f"?version=2"
            f"&token={self.dhan_access_token}"
            f"&clientId={self.dhan_client_id}"
            f"&authType=2"
        )

    # ── Trading Orchestrator (Step 14.1 — Step 14 was already used for
    # the Persistence Layer; see README numbering) ─────────────────
    orchestrator_auto_start: bool = False           # start the orchestrator from app.py's lifespan at process boot
    orchestrator_auto_recovery: bool = True          # call RecoveryService.recover() during startup
    orchestrator_shutdown_timeout_seconds: float = 10.0
    orchestrator_health_check_interval_seconds: float = 30.0
    orchestrator_reconnect_interval_seconds: float = 5.0
    orchestrator_max_retry_count: int = 3
    orchestrator_session_poll_interval_seconds: float = 15.0
    orchestrator_auto_route_decisions: bool = False  # opt-in: DECISION_APPROVED -> Risk -> Order Execution
    orchestrator_default_order_quantity: int = 1     # placeholder only — no position-sizing engine exists yet
    orchestrator_default_stop_loss_percent: float = 20.0  # matches tme_initial_stop_loss_percent's default — used only when auto-routing
    orchestrator_auto_wire_market_data: bool = False  # opt-in: Market Data -> Candle Builder -> Signal -> Decision
    orchestrator_live_signal_timeframe: str = "5m"
    orchestrator_live_signal_ema_fast_period: int = 9
    orchestrator_live_signal_ema_slow_period: int = 21
    orchestrator_live_signal_rsi_period: int = 14
    orchestrator_live_signal_max_candle_history: int = 200

    # ── Convenience properties ────────────────────────────────────
    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def is_development(self) -> bool:
        return self.app_env == "development"


@lru_cache
def get_settings() -> Settings:
    """
    Return a cached Settings instance.

    Import and call this anywhere in the app:
        from src.core.config import get_settings
        settings = get_settings()
    """
    return Settings()
