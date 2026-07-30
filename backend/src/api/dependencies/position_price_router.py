"""
api/dependencies/position_price_router.py

FastAPI dependency provider for PositionPriceRouter.

Same module-level-singleton composition-root shape as api/dependencies/
trade.py: built once at import time from the existing get_broker()/
get_market_data_service_singleton() singletons (no new state sources),
then registered directly with TradeManagementEngine.on_event() here —
mirroring trade.py's own _engine.on_event(_on_trade_event) line, kept in
this file rather than added to trade.py so this integration stays a
single, self-contained addition.

Tick ingestion (MarketDataService.on_tick(router.handle_tick)) is NOT
wired here — that happens in TradingOrchestrator.start(), the same place
and same auto_wire_market_data gate LiveSignalRouter's tick wiring
already uses (see services/trading_orchestrator.py).
"""

from typing import Annotated

from fastapi import Depends

from src.api.dependencies.broker import get_broker
from src.api.dependencies.market_data import get_market_data_service_singleton
from src.api.dependencies.trade import get_trade_management_engine
from src.services.position_price_router import PositionPriceRouter

_router = PositionPriceRouter(get_broker(), get_market_data_service_singleton())
get_trade_management_engine().on_event(_router.on_trade_event)


def get_position_price_router() -> PositionPriceRouter:
    return _router


PositionPriceRouterDep = Annotated[PositionPriceRouter, Depends(get_position_price_router)]
