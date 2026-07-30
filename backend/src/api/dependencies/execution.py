"""
api/dependencies/execution.py

FastAPI dependency providers for the Order Execution Engine.

Reuses every existing singleton rather than introducing new global
state beyond the two genuinely new components this step adds:
  - broker: the SAME IBroker singleton (PaperBroker or DhanBroker,
    whichever TRADING_MODE selected) every other engine already depends
    on, via get_broker() (api/dependencies/broker.py) — unchanged.
  - trade_management_engine: the SAME TradeManagementEngine singleton
    Step 13 wired, via get_trade_management_engine() (api/dependencies/trade.py)
    — unchanged. OrderExecutionEngine only ever calls its existing,
    public reconcile() method.

OrderExecutionEngine and OrderMonitor are the two new singletons this
step adds — the minimum needed for a stateful engine plus its (not
auto-started) background poller, matching every prior *Engine/*Monitor
pair in this codebase.
"""

from typing import Annotated

from fastapi import Depends

from src.api.dependencies.broker import get_broker
from src.api.dependencies.trade import get_trade_management_engine
from src.core.config import Settings, get_settings
from src.domain.interfaces.broker import IBroker
from src.services.execution_configuration import ExecutionConfiguration
from src.services.order_execution_engine import OrderExecutionEngine
from src.services.order_monitor import OrderMonitor
from src.services.trade_management_engine import TradeManagementEngine


def _build_config(settings: Settings) -> ExecutionConfiguration:
    return ExecutionConfiguration(
        retry_count=settings.execution_retry_count,
        retry_delay_seconds=settings.execution_retry_delay_seconds,
        execution_timeout_seconds=settings.execution_timeout_seconds,
        polling_interval_seconds=settings.execution_polling_interval_seconds,
        history_max_size=settings.execution_history_max_size,
    )


_settings = get_settings()
_config = _build_config(_settings)
_broker: IBroker = get_broker()
_trade_management_engine: TradeManagementEngine = get_trade_management_engine()

_engine = OrderExecutionEngine(broker=_broker, config=_config, trade_management_engine=_trade_management_engine)
_monitor = OrderMonitor(_engine, _config)


def get_execution_config() -> ExecutionConfiguration:
    return _config


def get_order_execution_engine() -> OrderExecutionEngine:
    return _engine


def get_order_monitor() -> OrderMonitor:
    return _monitor


ExecutionConfigDep = Annotated[ExecutionConfiguration, Depends(get_execution_config)]
OrderExecutionEngineDep = Annotated[OrderExecutionEngine, Depends(get_order_execution_engine)]
OrderMonitorDep = Annotated[OrderMonitor, Depends(get_order_monitor)]
