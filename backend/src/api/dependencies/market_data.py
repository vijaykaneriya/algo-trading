"""
api/dependencies/market_data.py

FastAPI dependency provider for MarketDataService.

Step 14.1 (Trading Orchestrator) change: the construction logic that used
to live inline in app.py's `_build_market_data_service` moved here, so
there is exactly one MarketDataService instance, reachable two ways:
  - get_market_data_service(request) — the existing Request-scoped
    accessor every current route already depends on. Unchanged signature,
    unchanged behavior, still reads from app.state (app.py's lifespan
    assigns app.state.market_data_service = get_market_data_service_singleton()
    instead of building a second, separate instance).
  - get_market_data_service_singleton() — a plain module-level getter,
    the same shape every other engine's DI file already uses
    (get_broker(), get_trade_management_engine(), ...). This is what
    TradingOrchestrator needs: it's built once at import time, before
    any request/app.state exists, so it cannot depend on a Request.

This does not change MarketDataService's own request-scoped test
isolation story for anything already depending on the Request-based
accessor — create_app() can still be called multiple times in tests;
each call's lifespan simply assigns the SAME process-wide singleton to
that app's state, matching how every other cross-request singleton in
this codebase (broker, engines) already behaves.
"""

from typing import Annotated

from fastapi import Depends, Request
from loguru import logger

from src.api.realtime.connection_manager import get_connection_manager
from src.api.realtime.tick_serializer import serialize_tick
from src.core.config import Settings, get_settings
from src.services.market_data_service import MarketDataConfig, MarketDataService


def _build_market_data_service(settings: Settings) -> MarketDataService:
    """Construct a MarketDataService from application settings. Moved verbatim from api/app.py."""
    config = MarketDataConfig(
        websocket_url=settings.websocket_url,
        access_token=settings.dhan_access_token,
        client_id=settings.dhan_client_id,
        reconnect_max_attempts=settings.websocket_reconnect_max_attempts,
        reconnect_base_delay=settings.websocket_reconnect_base_delay,
        reconnect_max_delay=settings.websocket_reconnect_max_delay,
    )
    service = MarketDataService(config=config)

    def _log_tick(tick) -> None:
        logger.debug(f"TICK | {tick}")

    async def _broadcast_tick(tick) -> None:
        # The "Future steps will replace callbacks with an event bus
        # when the Angular dashboard ... requires it" this class's own
        # docstring anticipated — see api/realtime/websocket_routes.py.
        await get_connection_manager().broadcast("market", {"category": "market", "type": "tick", "payload": serialize_tick(tick)})

    service.on_tick(_log_tick)
    service.on_tick(_broadcast_tick)
    service.on_connect(lambda reason: logger.info(f"MarketDataService: ON_CONNECT | {reason}"))
    service.on_disconnect(lambda reason: logger.info(f"MarketDataService: ON_DISCONNECT | {reason}"))
    service.on_error(lambda exc: logger.error(f"MarketDataService: ON_ERROR | {exc}"))

    return service


_market_data_service = _build_market_data_service(get_settings())


def get_market_data_service_singleton() -> MarketDataService:
    return _market_data_service


def get_market_data_service(request: Request) -> MarketDataService:
    """Retrieve the singleton MarketDataService from application state."""
    return request.app.state.market_data_service


MarketDataServiceDep = Annotated[MarketDataService, Depends(get_market_data_service)]
