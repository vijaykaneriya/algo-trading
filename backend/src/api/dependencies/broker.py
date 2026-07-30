"""
api/dependencies/broker.py

FastAPI dependency providers for the Broker Simulator.

Why a module-level registry instead of building IBroker per request?
  PaperBroker holds real state — the wallet, open positions, the order
  and trade books. Rebuilding it per request would reset your virtual
  account on every API call. A registry built once at import time is
  what lets POST /broker/start now and GET /broker/wallet a minute later
  see the same account, the same way a real broker session would.

This is also THE composition root for "PAPER vs LIVE is just a DI
choice." _build_broker() is the only place in the entire codebase that
imports PaperBroker or DhanBroker by name. TradingEngine, the routes,
everything else only ever sees IBroker.

DhanBroker is constructed here but its DhanHttpClient is NOT started at
construction time (see DhanBroker's own docstring) — building a
DhanBroker instance at import time, before the FastAPI lifespan has run,
never touches the network. Nothing places a real order until someone
calls POST /broker/start (or /broker/live/connect) AND TRADING_MODE=LIVE
AND DHAN_BROKER_DRY_RUN=false — three independent, explicit switches.
"""

from typing import Annotated

from fastapi import Depends, HTTPException
from loguru import logger

from src.core.config import Settings, get_settings
from src.domain.entities.trading_mode import TradingMode
from src.domain.interfaces.broker import IBroker
from src.services.brokers.dhan_broker import DhanBroker, DhanBrokerConfig
from src.services.brokers.paper_broker import BrokerConfig, PaperBroker
from src.services.risk_config import RiskConfig
from src.services.trading_engine import TradingEngine


def _build_risk_config(settings: Settings) -> RiskConfig:
    return RiskConfig(
        default_quantity=settings.default_quantity,
        default_stop_loss_percent=settings.default_stop_loss_percent,
        default_target_percent=settings.default_target_percent,
        default_trailing_stop_percent=settings.default_trailing_stop_percent,
        max_daily_loss=settings.max_daily_loss,
        max_open_trades=settings.max_open_trades,
        max_risk_per_trade_percent=settings.max_risk_per_trade_percent,
    )


def _build_broker(mode: TradingMode, settings: Settings) -> IBroker:
    if mode is TradingMode.PAPER:
        config = BrokerConfig(
            initial_capital=settings.initial_virtual_capital,
            brokerage_per_order=settings.brokerage_per_order,
        )
        return PaperBroker(config, _build_risk_config(settings))

    # mode is TradingMode.LIVE
    config = DhanBrokerConfig(
        client_id=settings.dhan_client_id,
        access_token=settings.dhan_access_token,
        base_url=settings.dhan_base_url,
        timeout=settings.dhan_broker_order_timeout,
        dry_run=settings.dhan_broker_dry_run,
        product_type=settings.dhan_broker_product_type,
        max_order_quantity=settings.dhan_broker_max_order_quantity,
        get_retry_max_attempts=settings.dhan_broker_get_retry_max_attempts,
    )
    return DhanBroker(config)


class _BrokerRegistry:
    """Holds the single active IBroker instance and the mode it was built for."""

    def __init__(self, settings: Settings) -> None:
        requested_mode = TradingMode(settings.trading_mode)
        try:
            self.broker: IBroker = _build_broker(requested_mode, settings)
            self.mode = requested_mode
        except Exception as exc:
            # Broker *construction* should never fail (DhanBroker doesn't
            # touch the network until start() is called) — but a bad
            # TRADING_MODE/config value at startup must still never take
            # the whole app down. Fall back to PAPER (always safe) and
            # make the misconfiguration loud in the logs instead of silent.
            logger.error(
                f"BrokerRegistry: cannot start in {requested_mode.value} mode ({exc}) "
                f"— falling back to PAPER"
            )
            self.broker = _build_broker(TradingMode.PAPER, settings)
            self.mode = TradingMode.PAPER
        if self.mode is TradingMode.LIVE:
            logger.warning(
                f"BrokerRegistry: starting in LIVE mode | "
                f"dry_run={settings.dhan_broker_dry_run} — "
                f"{'no real orders will be placed' if settings.dhan_broker_dry_run else 'REAL ORDERS CAN BE PLACED once connected'}"
            )

    def change_mode(self, mode: TradingMode, settings: Settings) -> IBroker:
        if mode is self.mode:
            return self.broker
        self.broker = _build_broker(mode, settings)
        self.mode = mode
        return self.broker


_registry = _BrokerRegistry(get_settings())


def get_broker_registry() -> _BrokerRegistry:
    return _registry


def get_broker() -> IBroker:
    return _registry.broker


def get_dhan_broker() -> DhanBroker:
    """
    For /broker/live/* diagnostic routes only — these are explicitly
    DhanBroker-specific (connection status, dry_run, emergency stop) and
    are allowed to depend on it concretely, unlike TradingEngine which
    never does. Raises 400 if the active broker isn't DhanBroker (i.e.
    TRADING_MODE=PAPER) rather than returning misleading PAPER-mode data.
    """
    if not isinstance(_registry.broker, DhanBroker):
        raise HTTPException(
            status_code=400,
            detail=f"Not in LIVE mode (current mode: {_registry.mode.value}). Live broker diagnostics unavailable.",
        )
    return _registry.broker


def get_trading_engine(
    broker: Annotated[IBroker, Depends(get_broker)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> TradingEngine:
    return TradingEngine(broker, _build_risk_config(settings))


BrokerDep = Annotated[IBroker, Depends(get_broker)]
TradingEngineDep = Annotated[TradingEngine, Depends(get_trading_engine)]
BrokerRegistryDep = Annotated[_BrokerRegistry, Depends(get_broker_registry)]
DhanBrokerDep = Annotated[DhanBroker, Depends(get_dhan_broker)]
