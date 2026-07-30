"""
api/dependencies/context.py

FastAPI dependency providers for the Market Context Engine.

Module-level singleton, same reasoning as every other engine in this
codebase: the current snapshot, its history, and the candle cache are
real state that must persist across requests.

expiry_source is obtained via get_instrument_selection_engine() from
api/dependencies/instrument.py — the SAME already-built
InstrumentSelectionEngine singleton Step 10.5 wired, read only through
its public get_current_expiry() method. Because ExpirySource is a
typing.Protocol (structural typing), passing that concrete engine
instance here satisfies the type with zero changes to that file — see
domain/interfaces/expiry_source.py.

MarketContextDataProvider owns its own DhanHttpClient (never
app.state.dhan_client) for the same reason DhanInstrumentProvider does:
this module is built at import time, before the FastAPI lifespan runs.
"""

from datetime import time
from typing import Annotated

from fastapi import Depends

from src.api.dependencies.instrument import get_instrument_selection_engine
from src.core.config import Settings, get_settings
from src.domain.entities.interval import CandleInterval
from src.domain.interfaces.expiry_source import ExpirySource
from src.infrastructure.dhan.config import DhanConfig
from src.services.context_analyzer import ContextAnalyzer
from src.services.context_cache import ContextCache
from src.services.context_configuration import ContextConfiguration
from src.services.context_monitor import ContextMonitor
from src.services.context_publisher import ContextPublisher
from src.services.context_scorer import ContextScorer
from src.services.indicator_service import IndicatorService
from src.services.market_context_data_provider import MarketContextDataProvider
from src.services.market_context_engine import MarketContextEngine
from src.services.market_health_analyzer import MarketHealthAnalyzer
from src.services.market_session_analyzer import MarketSessionAnalyzer
from src.services.momentum_analyzer import MomentumAnalyzer
from src.services.trend_analyzer import TrendAnalyzer
from src.services.volatility_analyzer import VolatilityAnalyzer


def _parse_hhmm(value: str) -> time:
    hour, minute = value.split(":")
    return time(hour=int(hour), minute=int(minute))


def _build_config(settings: Settings) -> ContextConfiguration:
    return ContextConfiguration(
        underlying_symbol=settings.context_underlying_symbol,
        underlying_security_id=settings.context_underlying_security_id,
        underlying_exchange=settings.context_underlying_exchange,
        candle_interval=CandleInterval(settings.context_candle_interval),
        lookback_days=settings.context_lookback_days,
        market_open_time=_parse_hhmm(settings.context_market_open_time),
        market_close_time=_parse_hhmm(settings.context_market_close_time),
        pre_open_start_time=_parse_hhmm(settings.context_pre_open_start_time),
        opening_session_minutes=settings.context_opening_session_minutes,
        mid_session_start_time=_parse_hhmm(settings.context_mid_session_start_time),
        afternoon_session_start_time=_parse_hhmm(settings.context_afternoon_session_start_time),
        closing_session_minutes=settings.context_closing_session_minutes,
        post_market_end_time=_parse_hhmm(settings.context_post_market_end_time),
        trading_blocked_open_minutes=settings.context_trading_blocked_open_minutes,
        trading_blocked_close_minutes=settings.context_trading_blocked_close_minutes,
        trading_caution_open_minutes=settings.context_trading_caution_open_minutes,
        trading_caution_close_minutes=settings.context_trading_caution_close_minutes,
        lunch_break_enabled=settings.context_lunch_break_enabled,
        lunch_start_time=_parse_hhmm(settings.context_lunch_start_time),
        lunch_end_time=_parse_hhmm(settings.context_lunch_end_time),
        trend_fast_ema_period=settings.context_trend_fast_ema_period,
        trend_slow_ema_period=settings.context_trend_slow_ema_period,
        trend_strong_threshold_percent=settings.context_trend_strong_threshold_percent,
        trend_sideways_threshold_percent=settings.context_trend_sideways_threshold_percent,
        volatility_atr_period=settings.context_volatility_atr_period,
        volatility_very_low_max_percent=settings.context_volatility_very_low_max_percent,
        volatility_low_max_percent=settings.context_volatility_low_max_percent,
        volatility_normal_max_percent=settings.context_volatility_normal_max_percent,
        volatility_high_max_percent=settings.context_volatility_high_max_percent,
        momentum_roc_period=settings.context_momentum_roc_period,
        momentum_strong_bullish_min_percent=settings.context_momentum_strong_bullish_min_percent,
        momentum_bullish_min_percent=settings.context_momentum_bullish_min_percent,
        momentum_bearish_max_percent=settings.context_momentum_bearish_max_percent,
        momentum_strong_bearish_max_percent=settings.context_momentum_strong_bearish_max_percent,
        health_range_lookback=settings.context_health_range_lookback,
        health_range_expansion_multiplier=settings.context_health_range_expansion_multiplier,
        health_range_contraction_multiplier=settings.context_health_range_contraction_multiplier,
        health_volume_lookback=settings.context_health_volume_lookback,
        health_volume_high_multiplier=settings.context_health_volume_high_multiplier,
        health_volume_low_multiplier=settings.context_health_volume_low_multiplier,
        health_gap_significant_percent=settings.context_health_gap_significant_percent,
        health_gap_score_divisor=settings.context_health_gap_score_divisor,
        health_stability_lookback=settings.context_health_stability_lookback,
        health_stability_max_stdev_percent=settings.context_health_stability_max_stdev_percent,
        weight_trend=settings.context_weight_trend,
        weight_volatility=settings.context_weight_volatility,
        weight_momentum=settings.context_weight_momentum,
        weight_health=settings.context_weight_health,
        weight_trading_window=settings.context_weight_trading_window,
        score_poor_max=settings.context_score_poor_max,
        score_average_max=settings.context_score_average_max,
        score_good_max=settings.context_score_good_max,
        status_favorable_min_score=settings.context_status_favorable_min_score,
        status_unfavorable_max_score=settings.context_status_unfavorable_max_score,
        snapshot_cache_ttl_seconds=settings.context_snapshot_cache_ttl_seconds,
        candle_cache_ttl_seconds=settings.context_candle_cache_ttl_seconds,
        history_max_size=settings.context_history_max_size,
        context_interval_seconds=settings.context_interval_seconds,
    )


_settings = get_settings()
_config = _build_config(_settings)
_cache = ContextCache(_config.snapshot_cache_ttl_seconds, _config.history_max_size)
_publisher = ContextPublisher()
_indicator_service = IndicatorService()

_data_provider = MarketContextDataProvider(
    DhanConfig(
        client_id=_settings.dhan_client_id,
        access_token=_settings.dhan_access_token,
        base_url=_settings.dhan_base_url,
        timeout=_settings.dhan_timeout,
    )
)

_expiry_source: ExpirySource = get_instrument_selection_engine()

_context_analyzer = ContextAnalyzer(
    session_analyzer=MarketSessionAnalyzer(),
    trend_analyzer=TrendAnalyzer(_indicator_service),
    volatility_analyzer=VolatilityAnalyzer(_indicator_service),
    momentum_analyzer=MomentumAnalyzer(),
    health_analyzer=MarketHealthAnalyzer(),
    scorer=ContextScorer(),
    expiry_source=_expiry_source,
)

_engine = MarketContextEngine(
    data_provider=_data_provider,
    context_analyzer=_context_analyzer,
    cache=_cache,
    publisher=_publisher,
    config=_config,
)
_monitor = ContextMonitor(_engine, interval_seconds=_config.context_interval_seconds)


def get_context_config() -> ContextConfiguration:
    return _config


def get_context_cache() -> ContextCache:
    return _cache


def get_market_context_engine() -> MarketContextEngine:
    return _engine


def get_context_monitor() -> ContextMonitor:
    return _monitor


ContextConfigDep = Annotated[ContextConfiguration, Depends(get_context_config)]
ContextCacheDep = Annotated[ContextCache, Depends(get_context_cache)]
MarketContextEngineDep = Annotated[MarketContextEngine, Depends(get_market_context_engine)]
ContextMonitorDep = Annotated[ContextMonitor, Depends(get_context_monitor)]
