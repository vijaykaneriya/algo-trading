"""
services/context_configuration.py

ContextConfiguration — every tunable the session analyzer, the four
market analyzers, and the scorer read, built once from Settings in the
DI layer ("read all values from configuration... never hardcode
values"). Deliberately mutable, same reasoning as every other *Config
dataclass in this codebase (RiskManagerConfig, InstrumentSelectionConfig,
ScannerConfiguration): POST /context/config mutates fields in place, and
every analyzer holding a reference sees the update on its next call.

underlying_security_id/underlying_exchange are independent of
InstrumentSelectionConfig's underlying fields (Step 10.5) even though
they default to the same NIFTY index — this engine is meant to be
"reusable by any strategy" per the spec, including one trading a
DIFFERENT underlying's options while reading NIFTY's context (or vice
versa), so the two configs are deliberately not coupled together.

Scoring uses structural formulas (ordinal position, distance-from-normal)
rather than a hardcoded point-value table per enum member — see
ContextScorer — so only the five category WEIGHTS and the score/status
band boundaries need to be configuration here, the same design choice
CandidateScorer made in Step 10.6.
"""

from dataclasses import dataclass
from datetime import time

from src.domain.entities.interval import CandleInterval


@dataclass
class ContextConfiguration:
    # Underlying + historical data source
    underlying_symbol: str
    underlying_security_id: str
    underlying_exchange: str
    candle_interval: CandleInterval
    lookback_days: int

    # Session boundaries (all IST wall-clock times)
    market_open_time: time
    market_close_time: time
    pre_open_start_time: time
    opening_session_minutes: int
    mid_session_start_time: time
    afternoon_session_start_time: time
    closing_session_minutes: int
    post_market_end_time: time

    # Trading window buffers around session boundaries
    trading_blocked_open_minutes: int
    trading_blocked_close_minutes: int
    trading_caution_open_minutes: int
    trading_caution_close_minutes: int
    lunch_break_enabled: bool
    lunch_start_time: time
    lunch_end_time: time

    # Trend (EMA spread)
    trend_fast_ema_period: int
    trend_slow_ema_period: int
    trend_strong_threshold_percent: float
    trend_sideways_threshold_percent: float

    # Volatility (ATR % of price) — see VolatilityAnalyzer for the
    # external-source override point (future VIX support)
    volatility_atr_period: int
    volatility_very_low_max_percent: float
    volatility_low_max_percent: float
    volatility_normal_max_percent: float
    volatility_high_max_percent: float

    # Momentum (rate of change)
    momentum_roc_period: int
    momentum_strong_bullish_min_percent: float
    momentum_bullish_min_percent: float
    momentum_bearish_max_percent: float
    momentum_strong_bearish_max_percent: float

    # Market health
    health_range_lookback: int
    health_range_expansion_multiplier: float
    health_range_contraction_multiplier: float
    health_volume_lookback: int
    health_volume_high_multiplier: float
    health_volume_low_multiplier: float
    health_gap_significant_percent: float
    health_gap_score_divisor: float
    health_stability_lookback: int
    health_stability_max_stdev_percent: float

    # Scoring weights (relative, normalized by ContextScorer)
    weight_trend: float
    weight_volatility: float
    weight_momentum: float
    weight_health: float
    weight_trading_window: float

    # Score/status bands
    score_poor_max: float
    score_average_max: float
    score_good_max: float
    status_favorable_min_score: float
    status_unfavorable_max_score: float

    # Cache / scheduling
    snapshot_cache_ttl_seconds: float
    candle_cache_ttl_seconds: float
    history_max_size: int
    context_interval_seconds: float
