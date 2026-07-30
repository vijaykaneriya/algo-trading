"""
api/dependencies/strategy.py

FastAPI dependency providers for Strategy Management.

Module-level singleton, same reasoning as every other engine in this
codebase (ScannerEngine, RiskManager, TradeManagementEngine): the
StrategyManager's registered-strategy set is real state that must
persist across requests.

DemoStrategy used to be registered here at import time, as the one
concrete Strategy needed to make StrategyManager's reconciliation
observable before any real Strategy-Builder-authored strategy existed.
Real strategies (Instrument Selection & Option Resolution Framework)
now register the same way via LiveStrategyRuntime.register() at deploy
time, making the demo placeholder redundant — removed rather than kept
alongside real strategies as clutter.

StrategyRegistryService is built from this StrategyManager plus the
already-existing PersistenceService singleton (api/dependencies/database.py)
— reused, not duplicated.
"""

from typing import Annotated

from fastapi import Depends

from src.api.dependencies.candle_builder import get_candle_builder
from src.api.dependencies.database import get_persistence_service
from src.api.dependencies.index_underlying import get_index_underlying_registry
from src.api.dependencies.indicator import get_indicator_service
from src.api.dependencies.market_data import get_market_data_service_singleton
from src.api.dependencies.signal_engine import get_signal_engine
from src.core.config import Settings, get_settings
from src.domain.entities.strategy_config import StrategyConfig
from src.domain.entities.timeframe import Timeframe
from src.services.live_strategy_runtime import LiveStrategyRuntime
from src.services.strategy_manager import StrategyManager
from src.services.strategy_registry_service import StrategyRegistryService


def _build_default_config(settings: Settings) -> StrategyConfig:
    return StrategyConfig(
        priority=settings.strategy_default_priority,
        max_positions=settings.strategy_default_max_positions,
        max_trades_per_day=settings.strategy_default_max_trades_per_day,
        trading_session=settings.strategy_default_trading_session,
        risk_profile=settings.strategy_default_risk_profile,
        cooldown_seconds=settings.strategy_default_cooldown_seconds,
        execution_mode=settings.strategy_default_execution_mode,
    )


_settings = get_settings()
_default_config = _build_default_config(_settings)

_manager = StrategyManager()

_runtime = LiveStrategyRuntime(
    _manager,
    get_indicator_service(),
    get_signal_engine(),
    get_candle_builder(),
    timeframe=Timeframe(_settings.orchestrator_live_signal_timeframe),
    market_data_service=get_market_data_service_singleton(),
    underlying_registry=get_index_underlying_registry(),
)

_registry_service = StrategyRegistryService(
    _manager, get_persistence_service(), _default_config, runtime=_runtime, underlying_registry=get_index_underlying_registry()
)


def get_strategy_manager() -> StrategyManager:
    return _manager


def get_live_strategy_runtime() -> LiveStrategyRuntime:
    return _runtime


def get_strategy_registry_service() -> StrategyRegistryService:
    return _registry_service


StrategyManagerDep = Annotated[StrategyManager, Depends(get_strategy_manager)]
LiveStrategyRuntimeDep = Annotated[LiveStrategyRuntime, Depends(get_live_strategy_runtime)]
StrategyRegistryServiceDep = Annotated[StrategyRegistryService, Depends(get_strategy_registry_service)]
