"""
api/v1/schemas/context.py

Pydantic v2 schemas for the Market Context Engine API.
"""

from datetime import datetime

from pydantic import BaseModel

from src.domain.entities.context_score import ContextScoreLabel, ContextStatus
from src.domain.entities.context_snapshot import ContextSnapshot
from src.domain.entities.expiry_context import ExpiryContextType
from src.domain.entities.market_health import GapDirection, RangeState, VolumeParticipation
from src.domain.entities.market_momentum import MomentumState
from src.domain.entities.market_session import MarketSession, TradingWindowStatus
from src.domain.entities.market_trend import TrendDirection
from src.domain.entities.market_volatility import VolatilityLevel
from src.services.context_configuration import ContextConfiguration


class MarketHealthResponse(BaseModel):
    gap_percent: float
    gap_direction: GapDirection
    range_state: RangeState
    volume_participation: VolumeParticipation
    price_stable: bool
    trend_continuation: bool
    market_breadth: float | None


class ExpiryContextResponse(BaseModel):
    expiry_type: ExpiryContextType
    expiry_date: str | None
    days_to_expiry: int | None


class ContextScoreResponse(BaseModel):
    value: float
    label: ContextScoreLabel
    breakdown: dict[str, float]


class ContextSnapshotResponse(BaseModel):
    session: MarketSession
    trading_window: TradingWindowStatus
    trend: TrendDirection
    volatility: VolatilityLevel
    momentum: MomentumState
    market_health: MarketHealthResponse
    expiry_context: ExpiryContextResponse
    score: ContextScoreResponse
    status: ContextStatus
    timestamp: datetime

    @classmethod
    def from_domain(cls, snapshot: ContextSnapshot) -> "ContextSnapshotResponse":
        return cls(
            session=snapshot.session,
            trading_window=snapshot.trading_window,
            trend=snapshot.trend,
            volatility=snapshot.volatility,
            momentum=snapshot.momentum,
            market_health=MarketHealthResponse(
                gap_percent=snapshot.market_health.gap_percent,
                gap_direction=snapshot.market_health.gap_direction,
                range_state=snapshot.market_health.range_state,
                volume_participation=snapshot.market_health.volume_participation,
                price_stable=snapshot.market_health.price_stable,
                trend_continuation=snapshot.market_health.trend_continuation,
                market_breadth=snapshot.market_health.market_breadth,
            ),
            expiry_context=ExpiryContextResponse(
                expiry_type=snapshot.expiry_context.expiry_type,
                expiry_date=snapshot.expiry_context.expiry_date.isoformat() if snapshot.expiry_context.expiry_date else None,
                days_to_expiry=snapshot.expiry_context.days_to_expiry,
            ),
            score=ContextScoreResponse(value=snapshot.score.value, label=snapshot.score.label, breakdown=snapshot.score.breakdown),
            status=snapshot.status,
            timestamp=snapshot.timestamp,
        )


class ContextHistoryResponse(BaseModel):
    count: int
    history: list[ContextSnapshotResponse]


class ContextRefreshResponse(BaseModel):
    reason: str
    status: ContextStatus
    score: float
    timestamp: datetime


class ContextConfigResponse(BaseModel):
    underlying_symbol: str
    underlying_security_id: str
    underlying_exchange: str
    candle_interval: str
    lookback_days: int
    market_open_time: str
    market_close_time: str
    pre_open_start_time: str
    opening_session_minutes: int
    mid_session_start_time: str
    afternoon_session_start_time: str
    closing_session_minutes: int
    post_market_end_time: str
    trading_blocked_open_minutes: int
    trading_blocked_close_minutes: int
    trading_caution_open_minutes: int
    trading_caution_close_minutes: int
    lunch_break_enabled: bool
    lunch_start_time: str
    lunch_end_time: str
    trend_fast_ema_period: int
    trend_slow_ema_period: int
    trend_strong_threshold_percent: float
    trend_sideways_threshold_percent: float
    volatility_atr_period: int
    volatility_very_low_max_percent: float
    volatility_low_max_percent: float
    volatility_normal_max_percent: float
    volatility_high_max_percent: float
    momentum_roc_period: int
    momentum_strong_bullish_min_percent: float
    momentum_bullish_min_percent: float
    momentum_bearish_max_percent: float
    momentum_strong_bearish_max_percent: float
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
    weight_trend: float
    weight_volatility: float
    weight_momentum: float
    weight_health: float
    weight_trading_window: float
    score_poor_max: float
    score_average_max: float
    score_good_max: float
    status_favorable_min_score: float
    status_unfavorable_max_score: float
    snapshot_cache_ttl_seconds: float
    candle_cache_ttl_seconds: float
    history_max_size: int
    context_interval_seconds: float

    @classmethod
    def from_domain(cls, config: ContextConfiguration) -> "ContextConfigResponse":
        data = dict(config.__dict__)
        data["candle_interval"] = config.candle_interval.value
        for field_name in (
            "market_open_time", "market_close_time", "pre_open_start_time", "mid_session_start_time",
            "afternoon_session_start_time", "post_market_end_time", "lunch_start_time", "lunch_end_time",
        ):
            data[field_name] = data[field_name].isoformat()
        return cls(**data)


class ContextConfigUpdateRequest(BaseModel):
    """All fields optional — POST /context/config only changes what you send."""

    lookback_days: int | None = None
    trading_blocked_open_minutes: int | None = None
    trading_blocked_close_minutes: int | None = None
    trading_caution_open_minutes: int | None = None
    trading_caution_close_minutes: int | None = None
    lunch_break_enabled: bool | None = None
    trend_fast_ema_period: int | None = None
    trend_slow_ema_period: int | None = None
    trend_strong_threshold_percent: float | None = None
    trend_sideways_threshold_percent: float | None = None
    volatility_atr_period: int | None = None
    volatility_very_low_max_percent: float | None = None
    volatility_low_max_percent: float | None = None
    volatility_normal_max_percent: float | None = None
    volatility_high_max_percent: float | None = None
    momentum_roc_period: int | None = None
    momentum_strong_bullish_min_percent: float | None = None
    momentum_bullish_min_percent: float | None = None
    momentum_bearish_max_percent: float | None = None
    momentum_strong_bearish_max_percent: float | None = None
    weight_trend: float | None = None
    weight_volatility: float | None = None
    weight_momentum: float | None = None
    weight_health: float | None = None
    weight_trading_window: float | None = None
    score_poor_max: float | None = None
    score_average_max: float | None = None
    score_good_max: float | None = None
    status_favorable_min_score: float | None = None
    status_unfavorable_max_score: float | None = None
    snapshot_cache_ttl_seconds: float | None = None
    candle_cache_ttl_seconds: float | None = None
    context_interval_seconds: float | None = None
