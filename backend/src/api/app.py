"""
api/app.py

FastAPI application factory.

Why a factory function instead of a module-level `app`?
  - Allows creating isolated app instances in tests with different configs.
  - Makes the startup/shutdown lifecycle explicit and testable.
  - Keeps the entry point (main.py) clean and separate.
"""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from dataclasses import asdict

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from loguru import logger

from src.core.config import Settings, get_settings
from src.core.exceptions import AppError
from src.core.logging import setup_logging
from src.infrastructure.dhan.client import DhanHttpClient
from src.infrastructure.dhan.config import DhanConfig


def _build_dhan_client(settings: Settings) -> DhanHttpClient:
    """Construct a DhanHttpClient from application settings."""
    config = DhanConfig(
        client_id=settings.dhan_client_id,
        access_token=settings.dhan_access_token,
        base_url=settings.dhan_base_url,
        timeout=settings.dhan_timeout,
    )
    return DhanHttpClient(config)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """
    Manage application startup and shutdown.

    Startup  (before yield): initialise shared resources.
    Shutdown (after yield) : close resources gracefully.
    """
    setup_logging()
    settings = get_settings()

    # ── Initialise Dhan HTTP client ───────────────────────────────
    dhan_client = _build_dhan_client(settings)
    await dhan_client.start()
    app.state.dhan_client = dhan_client

    # ── Initialise MarketDataService (WebSocket) ──────────────────
    # Built once as a module-level singleton (api/dependencies/market_data.py)
    # so both Request-scoped routes and the Trading Orchestrator share the
    # same instance. Not auto-connected here directly — either
    # POST /api/v1/market/connect or the orchestrator's own startup
    # sequence (if orchestrator_auto_start is enabled) connects it.
    from src.api.dependencies.market_data import get_market_data_service_singleton

    market_data_service = get_market_data_service_singleton()
    app.state.market_data_service = market_data_service

    # ── Trading Orchestrator (Step 14.1) ───────────────────────────
    # Constructed eagerly regardless (see api/dependencies/orchestrator.py
    # — a plain singleton, like every other engine), but only actually
    # started here if orchestrator_auto_start is set; otherwise it stays
    # in READY and a caller can start it via POST /orchestrator/start.
    from src.api.dependencies.orchestrator import get_trading_orchestrator

    orchestrator = get_trading_orchestrator()
    orchestrator.attach_market_data_service(market_data_service)
    app.state.orchestrator = orchestrator
    if settings.orchestrator_auto_start:
        await orchestrator.start()

    logger.info("Application started successfully")

    yield  # ← application runs here

    # ── Shutdown ──────────────────────────────────────────────────
    from src.domain.entities.orchestrator_state import OrchestratorState

    if orchestrator.state not in (OrchestratorState.STOPPED, OrchestratorState.READY, OrchestratorState.INITIALIZING):
        await orchestrator.stop()

    if market_data_service.is_connected:
        await market_data_service.disconnect()

    await dhan_client.stop()

    from src.api.dependencies.database import get_engine

    await get_engine().dispose()

    logger.info("Application shut down cleanly")


def create_app() -> FastAPI:
    """Create and return a fully configured FastAPI application instance."""
    settings = get_settings()

    app = FastAPI(
        title="Algo Trading Platform",
        description="Personal Algorithmic Trading Platform — Backend API",
        version="0.1.0",
        debug=settings.app_debug,
        docs_url="/docs" if not settings.is_production else None,
        redoc_url="/redoc" if not settings.is_production else None,
        lifespan=lifespan,
    )

    # ── CORS ─────────────────────────────────────────────────────
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ── Global exception handler ──────────────────────────────────
    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": exc.message},
        )

    # ── Health check ──────────────────────────────────────────────
    @app.get("/health", tags=["System"], summary="Health check")
    async def health_check() -> dict[str, str]:
        """
        Returns the current status and environment.
        Used by monitoring tools and the Angular app to verify connectivity.
        """
        return {"status": "ok", "env": settings.app_env}

    # ── Routers ───────────────────────────────────────────────────
    from src.api.dependencies.auth import get_current_user
    from src.api.realtime.websocket_routes import router as websocket_router
    from src.api.v1.routes.auth import router as auth_router
    from src.api.v1.routes.broker import router as broker_router
    from src.api.v1.routes.broker_live import router as broker_live_router
    from src.api.v1.routes.context import router as context_router
    from src.api.v1.routes.database import audit_router, db_router, history_router as persisted_history_router
    from src.api.v1.routes.decision import router as decision_router
    from src.api.v1.routes.dhan import router as dhan_router
    from src.api.v1.routes.execution import router as execution_router
    from src.api.v1.routes.history import router as history_router
    from src.api.v1.routes.indicator import router as indicator_router
    from src.api.v1.routes.instrument import router as instrument_router
    from src.api.v1.routes.market import router as market_router
    from src.api.v1.routes.orchestrator import router as orchestrator_router
    from src.api.v1.routes.risk import router as risk_router
    from src.api.v1.routes.scanner import router as scanner_router
    from src.api.v1.routes.signal import router as signal_router
    from src.api.v1.routes.strategy import router as strategy_router
    from src.api.v1.routes.strategy_builder import router as strategy_builder_router
    from src.api.v1.routes.strategy_templates import router as strategy_templates_router
    from src.api.v1.routes.trade import router as trade_router

    # auth_router is the one router that must stay reachable without a
    # token (it's how a token is obtained in the first place) — it does
    # its own per-route protection for /logout and /me (see that file).
    # Every OTHER router gets `dependencies=[Depends(get_current_user)]`
    # HERE, at the include_router call site, not inside the route files
    # themselves — zero lines changed in broker.py/trade.py/risk.py/etc.,
    # exactly the "avoid changing business logic inside those modules"
    # requirement this step was given.
    _protected = [Depends(get_current_user)]

    # No prefix — the Angular frontend's wsBaseUrl points at `ws://<host>/ws`
    # exactly (frontend/src/environments/environment.ts), not under /api/v1.
    # Auth happens inside the route itself (query-param token, see
    # api/realtime/auth.py) since a WebSocket upgrade can't carry the
    # Authorization header get_current_user's OAuth2PasswordBearer expects.
    app.include_router(websocket_router)

    app.include_router(auth_router, prefix="/api/v1")
    app.include_router(dhan_router, prefix="/api/v1", dependencies=_protected)
    app.include_router(history_router, prefix="/api/v1", dependencies=_protected)
    app.include_router(indicator_router, prefix="/api/v1", dependencies=_protected)
    app.include_router(market_router, prefix="/api/v1", dependencies=_protected)
    app.include_router(signal_router, prefix="/api/v1", dependencies=_protected)
    app.include_router(trade_router, prefix="/api/v1", dependencies=_protected)
    app.include_router(broker_router, prefix="/api/v1", dependencies=_protected)
    app.include_router(broker_live_router, prefix="/api/v1", dependencies=_protected)
    app.include_router(instrument_router, prefix="/api/v1", dependencies=_protected)
    app.include_router(scanner_router, prefix="/api/v1", dependencies=_protected)
    app.include_router(context_router, prefix="/api/v1", dependencies=_protected)
    app.include_router(decision_router, prefix="/api/v1", dependencies=_protected)
    app.include_router(execution_router, prefix="/api/v1", dependencies=_protected)
    app.include_router(risk_router, prefix="/api/v1", dependencies=_protected)
    app.include_router(db_router, prefix="/api/v1", dependencies=_protected)
    app.include_router(audit_router, prefix="/api/v1", dependencies=_protected)
    app.include_router(persisted_history_router, prefix="/api/v1", dependencies=_protected)
    app.include_router(orchestrator_router, prefix="/api/v1", dependencies=_protected)
    app.include_router(strategy_router, prefix="/api/v1", dependencies=_protected)
    app.include_router(strategy_builder_router, prefix="/api/v1", dependencies=_protected)
    app.include_router(strategy_templates_router, prefix="/api/v1", dependencies=_protected)

    return app
