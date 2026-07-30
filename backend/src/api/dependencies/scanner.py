"""
api/dependencies/scanner.py

FastAPI dependency providers for the Market Scanner.

Module-level singleton, same reasoning as every other engine in this
codebase (SignalEngine, RiskManager, TradeManagementEngine,
InstrumentSelectionEngine): the candidate list, statistics, and score/
price-history caches are real state that must persist across requests.

watchlist_source is obtained via get_instrument_selection_engine() from
api/dependencies/instrument.py — reading the SAME already-built
InstrumentSelectionEngine singleton Step 10.5 wired, through its public
get_watchlist()/get_current_atm()/get_current_expiry() methods only.
This is a read-only import of a getter function; nothing in the
Instrument Selection Engine's own files is touched. Because
WatchlistSource is a typing.Protocol (structural typing), passing that
concrete engine instance here satisfies the type without it declaring
any inheritance — see domain/interfaces/watchlist_source.py.

ScannerMarketDataAdapter is bound eagerly, right below, via
get_market_data_service_singleton() — per that getter's own docstring
(api/dependencies/market_data.py), MarketDataService has been a
module-level singleton (built at import time) since Step 14.1, the same
shape every other engine singleton in this file already uses; it is
NOT limited to the Request-scoped accessor some older comments in this
codebase still describe. The manual POST /scanner/run route also calls
adapter.bind() (bind() is idempotent) as a harmless no-op safety net.
"""

from typing import Annotated

from fastapi import Depends

from src.api.dependencies.instrument import get_instrument_selection_engine
from src.api.dependencies.market_data import get_market_data_service_singleton
from src.core.config import Settings, get_settings
from src.domain.interfaces.watchlist_source import WatchlistSource
from src.services.candidate_scorer import CandidateScorer
from src.services.scanner_cache import ScannerCache
from src.services.scanner_configuration import ScannerConfiguration
from src.services.scanner_engine import ScannerEngine
from src.services.scanner_filters.fresh_data_filter import FreshDataFilter
from src.services.scanner_filters.liquidity_filter import LiquidityFilter
from src.services.scanner_filters.market_data_validation_filter import MarketDataValidationFilter
from src.services.scanner_filters.premium_filter import PremiumFilter
from src.services.scanner_filters.price_movement_filter import PriceMovementFilter
from src.services.scanner_filters.spread_filter import SpreadFilter
from src.services.scanner_filters.volume_filter import VolumeFilter
from src.services.scanner_market_data_adapter import ScannerMarketDataAdapter
from src.services.scanner_monitor import ScannerMonitor
from src.services.scanner_pipeline import ScannerPipeline


def _build_config(settings: Settings) -> ScannerConfiguration:
    return ScannerConfiguration(
        min_premium=settings.scanner_min_premium,
        max_premium=settings.scanner_max_premium,
        min_volume=settings.scanner_min_volume,
        enable_volume_filter=settings.scanner_enable_volume_filter,
        enable_liquidity_filter=settings.scanner_enable_liquidity_filter,
        min_liquidity_score=settings.scanner_min_liquidity_score,
        max_spread_percent=settings.scanner_max_spread_percent,
        enable_spread_filter=settings.scanner_enable_spread_filter,
        no_movement_duration_seconds=settings.scanner_no_movement_duration_seconds,
        price_spike_percent=settings.scanner_price_spike_percent,
        max_data_age_seconds=settings.scanner_max_data_age_seconds,
        max_candidates=settings.scanner_max_candidates,
        scanner_interval_seconds=settings.scanner_interval_seconds,
        score_cache_ttl_seconds=settings.scanner_score_cache_ttl_seconds,
        weight_liquidity=settings.scanner_weight_liquidity,
        weight_volume=settings.scanner_weight_volume,
        weight_premium_quality=settings.scanner_weight_premium_quality,
        weight_spread=settings.scanner_weight_spread,
        weight_price_stability=settings.scanner_weight_price_stability,
        weight_freshness=settings.scanner_weight_freshness,
        weight_atm_proximity=settings.scanner_weight_atm_proximity,
    )


_settings = get_settings()
_config = _build_config(_settings)
_cache = ScannerCache(_config.score_cache_ttl_seconds)
_market_data_adapter = ScannerMarketDataAdapter()
_market_data_adapter.bind(get_market_data_service_singleton())
_scorer = CandidateScorer()

# Pipeline order matches the spec exactly:
# Market Data Validation -> Premium -> Volume -> Liquidity -> Spread -> Price Movement -> Fresh Data
_pipeline = ScannerPipeline(
    [
        MarketDataValidationFilter(),
        PremiumFilter(),
        VolumeFilter(),
        LiquidityFilter(),
        SpreadFilter(),
        PriceMovementFilter(),
        FreshDataFilter(),
    ]
)

_watchlist_source: WatchlistSource = get_instrument_selection_engine()

_engine = ScannerEngine(
    watchlist_source=_watchlist_source,
    market_data_adapter=_market_data_adapter,
    pipeline=_pipeline,
    scorer=_scorer,
    cache=_cache,
    config=_config,
)
_monitor = ScannerMonitor(_engine, interval_seconds=_config.scanner_interval_seconds)


def get_scanner_config() -> ScannerConfiguration:
    return _config


def get_scanner_cache() -> ScannerCache:
    return _cache


def get_scanner_market_data_adapter() -> ScannerMarketDataAdapter:
    return _market_data_adapter


def get_scanner_engine() -> ScannerEngine:
    return _engine


def get_scanner_monitor() -> ScannerMonitor:
    return _monitor


ScannerConfigDep = Annotated[ScannerConfiguration, Depends(get_scanner_config)]
ScannerCacheDep = Annotated[ScannerCache, Depends(get_scanner_cache)]
ScannerMarketDataAdapterDep = Annotated[ScannerMarketDataAdapter, Depends(get_scanner_market_data_adapter)]
ScannerEngineDep = Annotated[ScannerEngine, Depends(get_scanner_engine)]
ScannerMonitorDep = Annotated[ScannerMonitor, Depends(get_scanner_monitor)]
