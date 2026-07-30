"""
api/dependencies/orchestrator.py

FastAPI dependency provider for the Trading Orchestrator.

Singleton, same reasoning as every other stateful engine in this
codebase — but unlike those, TradingOrchestrator's constructor takes NO
engine it doesn't already get from an existing get_*() singleton getter.
Nothing here is instantiated fresh; this file is pure composition.

MarketDataService is attached via attach_market_data_service() rather
than passed to the constructor, because api/dependencies/market_data.py's
singleton and this module both build at import time in an order Python
doesn't guarantee — attaching it explicitly from app.py's lifespan
(which already awaits both) avoids any import-order fragility.
"""

from typing import Annotated

from fastapi import Depends

from src.api.dependencies.broker import get_broker
from src.api.dependencies.candle_builder import get_candle_builder
from src.api.dependencies.context import get_context_monitor, get_market_context_engine
from src.api.dependencies.database import get_db_admin_service, get_persistence_service
from src.api.dependencies.decision import get_decision_engine
from src.api.dependencies.execution import get_order_execution_engine, get_order_monitor
from src.api.dependencies.index_underlying import get_index_underlying_registry
from src.api.dependencies.indicator import get_indicator_service
from src.api.dependencies.instrument import get_instrument_monitor
from src.api.dependencies.instrument_resolution import get_instrument_resolution_service
from src.api.dependencies.position_price_router import get_position_price_router
from src.api.dependencies.risk import get_risk_manager
from src.api.dependencies.scanner import get_scanner_engine, get_scanner_monitor
from src.api.dependencies.signal_engine import get_signal_engine
from src.api.dependencies.strategy import get_strategy_registry_service
from src.api.dependencies.trade import get_trade_management_engine, get_trade_monitor
from src.core.config import Settings, get_settings
from src.domain.entities.timeframe import Timeframe
from src.services.decision_monitor import DecisionMonitor
from src.services.live_signal_router import LiveSignalRouter
from src.services.orchestrator_config import OrchestratorConfig
from src.services.recovery_service import RecoveryService
from src.services.trading_orchestrator import TradingOrchestrator


def _build_config(settings: Settings) -> OrchestratorConfig:
    # PAPER mode auto-enables the two wiring flags that make POST
    # /orchestrator/start actually connect market data and route decisions
    # through to execution — without this, a fresh deploy of a
    # symbol-bearing strategy would sit registered but never see a real
    # tick, since both flags default to False. `or` never *disables*
    # either flag if Settings already turns it on explicitly. LIVE mode
    # behavior is untouched — still exactly whatever Settings says, still
    # False by default, since real-money auto-wiring must stay an
    # explicit, deliberate opt-in.
    is_paper = settings.trading_mode == "PAPER"
    return OrchestratorConfig(
        auto_start=settings.orchestrator_auto_start,
        auto_recovery=settings.orchestrator_auto_recovery,
        shutdown_timeout_seconds=settings.orchestrator_shutdown_timeout_seconds,
        health_check_interval_seconds=settings.orchestrator_health_check_interval_seconds,
        reconnect_interval_seconds=settings.orchestrator_reconnect_interval_seconds,
        max_retry_count=settings.orchestrator_max_retry_count,
        session_poll_interval_seconds=settings.orchestrator_session_poll_interval_seconds,
        auto_route_decisions=settings.orchestrator_auto_route_decisions or is_paper,
        default_order_quantity=settings.orchestrator_default_order_quantity,
        default_stop_loss_percent=settings.orchestrator_default_stop_loss_percent,
        auto_wire_market_data=settings.orchestrator_auto_wire_market_data or is_paper,
        live_signal_timeframe=settings.orchestrator_live_signal_timeframe,
        live_signal_ema_fast_period=settings.orchestrator_live_signal_ema_fast_period,
        live_signal_ema_slow_period=settings.orchestrator_live_signal_ema_slow_period,
        live_signal_rsi_period=settings.orchestrator_live_signal_rsi_period,
        live_signal_max_candle_history=settings.orchestrator_live_signal_max_candle_history,
    )


def _build_live_signal_router(settings: Settings) -> LiveSignalRouter:
    timeframe = Timeframe(settings.orchestrator_live_signal_timeframe)
    candle_builder = get_candle_builder()
    signal_engine = get_signal_engine()
    return LiveSignalRouter(
        candle_builder,
        get_indicator_service(),
        signal_engine,
        timeframe=timeframe,
        strategy_names=signal_engine.list_strategies(),
        ema_fast_period=settings.orchestrator_live_signal_ema_fast_period,
        ema_slow_period=settings.orchestrator_live_signal_ema_slow_period,
        rsi_period=settings.orchestrator_live_signal_rsi_period,
        max_candle_history=settings.orchestrator_live_signal_max_candle_history,
    )


def _build_orchestrator() -> TradingOrchestrator:
    settings = get_settings()
    broker = get_broker()
    persistence = get_persistence_service()
    db_admin = get_db_admin_service()
    recovery_service = RecoveryService(
        get_trade_management_engine(), persistence, settings.trading_mode, strategy_registry=get_strategy_registry_service()
    )

    monitors = {
        "instrument": get_instrument_monitor(),
        "scanner": get_scanner_monitor(),
        "context": get_context_monitor(),
        "order": get_order_monitor(),
        "trade": get_trade_monitor(),
        "decision": DecisionMonitor(
            get_signal_engine(), get_decision_engine(), persistence=persistence,
            strategy_registry=get_strategy_registry_service(),
            resolution_service=get_instrument_resolution_service(),
            underlying_registry=get_index_underlying_registry(),
        ),
    }

    return TradingOrchestrator(
        broker=broker,
        recovery_service=recovery_service,
        monitors=monitors,
        decision_engine=get_decision_engine(),
        risk_manager=get_risk_manager(),
        order_execution_engine=get_order_execution_engine(),
        trade_management_engine=get_trade_management_engine(),
        market_context_engine=get_market_context_engine(),
        scanner_engine=get_scanner_engine(),
        database_health_check=db_admin.health_check,
        config=_build_config(settings),
        live_signal_router=_build_live_signal_router(settings),
        persistence=persistence,
        position_price_router=get_position_price_router(),
    )


_orchestrator = _build_orchestrator()


def get_trading_orchestrator() -> TradingOrchestrator:
    return _orchestrator


TradingOrchestratorDep = Annotated[TradingOrchestrator, Depends(get_trading_orchestrator)]
