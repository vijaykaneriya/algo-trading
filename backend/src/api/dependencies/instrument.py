"""
api/dependencies/instrument.py

FastAPI dependency providers for the Instrument Selection Engine.

Module-level singleton, same reasoning as SignalEngine/BrokerRegistry/
RiskManager/TradeManagementEngine: the watchlist, cache, and current
ATM/expiry are real state that must persist across requests.

DhanInstrumentProvider owns its own DhanHttpClient (never
app.state.dhan_client) for the same reason DhanBroker does: this module
is built at import time, before the FastAPI lifespan runs. Building it
never touches the network by itself — nothing calls the Dhan API until
POST /instrument/refresh (or the background InstrumentMonitor, not
auto-started here — see the note on TradeMonitor in Step 13 for why).

SubscriptionManager is wired with market_data_service=None here
deliberately: MarketDataService (Step 8) is a per-app-state object
created in app.py's lifespan, not available at this module's import
time. A future step that wants live subscriptions to actually fire needs
to pass the running MarketDataService in after startup — until then,
the watchlist itself is still fully correct; only live subscribing is a
no-op (logged, not silently swallowed — see SubscriptionManager).
"""

from typing import Annotated

from fastapi import Depends

from src.core.config import Settings, get_settings
from src.infrastructure.dhan.config import DhanConfig
from src.infrastructure.dhan.instrument_provider import DhanInstrumentProvider
from src.services.expiry_resolver import ExpiryResolver
from src.services.instrument_cache import InstrumentCache
from src.services.instrument_selection_config import InstrumentSelectionConfig
from src.services.instrument_selection_engine import InstrumentSelectionEngine
from src.services.instrument_validator import InstrumentValidator
from src.services.instrument_monitor import InstrumentMonitor
from src.services.option_chain_manager import OptionChainManager
from src.services.strike_calculator import StrikeCalculator
from src.services.subscription_manager import SubscriptionManager
from src.services.underlying_price_provider import UnderlyingPriceProvider
from src.services.watchlist_manager import WatchlistManager


def _build_config(settings: Settings) -> InstrumentSelectionConfig:
    return InstrumentSelectionConfig(
        underlying_symbol=settings.instrument_underlying_symbol,
        underlying_scrip=settings.instrument_underlying_scrip,
        underlying_segment=settings.instrument_underlying_segment,
        option_exchange_segment=settings.instrument_option_exchange_segment,
        strike_interval=settings.instrument_strike_interval,
        monitor_range=settings.instrument_monitor_range,
        enable_ce=settings.instrument_enable_ce,
        enable_pe=settings.instrument_enable_pe,
        default_lot_size=settings.instrument_default_lot_size,
        default_tick_size=settings.instrument_default_tick_size,
        watchlist_refresh_interval_seconds=settings.instrument_watchlist_refresh_interval_seconds,
        spot_refresh_interval_seconds=settings.instrument_spot_refresh_interval_seconds,
        max_instruments=settings.instrument_max_instruments,
        min_premium=settings.instrument_min_premium,
        max_premium=settings.instrument_max_premium,
        auto_expiry_switch=settings.instrument_auto_expiry_switch,
        auto_atm_shift=settings.instrument_auto_atm_shift,
        expiry_cache_ttl_seconds=settings.instrument_expiry_cache_ttl_seconds,
        option_chain_cache_ttl_seconds=settings.instrument_option_chain_cache_ttl_seconds,
    )


_settings = get_settings()
_config = _build_config(_settings)
_provider = DhanInstrumentProvider(
    DhanConfig(
        client_id=_settings.dhan_client_id,
        access_token=_settings.dhan_access_token,
        base_url=_settings.dhan_base_url,
        timeout=_settings.dhan_timeout,
    )
)
_cache = InstrumentCache(_config.expiry_cache_ttl_seconds, _config.option_chain_cache_ttl_seconds)
_option_chain_manager = OptionChainManager(_provider, _cache, StrikeCalculator(), InstrumentValidator(), _config)
_engine = InstrumentSelectionEngine(
    provider=_provider,
    cache=_cache,
    option_chain_manager=_option_chain_manager,
    watchlist_manager=WatchlistManager(),
    subscription_manager=SubscriptionManager(None),
    price_provider=UnderlyingPriceProvider(),
    expiry_resolver=ExpiryResolver(),
    config=_config,
)
_monitor = InstrumentMonitor(
    _engine,
    spot_interval_seconds=_config.spot_refresh_interval_seconds,
    watchlist_interval_seconds=_config.watchlist_refresh_interval_seconds,
)


def get_instrument_provider() -> DhanInstrumentProvider:
    return _provider


def get_instrument_cache() -> InstrumentCache:
    return _cache


def get_instrument_config() -> InstrumentSelectionConfig:
    return _config


def get_instrument_selection_engine() -> InstrumentSelectionEngine:
    return _engine


def get_instrument_monitor() -> InstrumentMonitor:
    return _monitor


InstrumentProviderDep = Annotated[DhanInstrumentProvider, Depends(get_instrument_provider)]
InstrumentCacheDep = Annotated[InstrumentCache, Depends(get_instrument_cache)]
InstrumentConfigDep = Annotated[InstrumentSelectionConfig, Depends(get_instrument_config)]
InstrumentSelectionEngineDep = Annotated[InstrumentSelectionEngine, Depends(get_instrument_selection_engine)]
InstrumentMonitorDep = Annotated[InstrumentMonitor, Depends(get_instrument_monitor)]
