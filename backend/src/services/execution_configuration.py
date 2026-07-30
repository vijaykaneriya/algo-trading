"""
services/execution_configuration.py

ExecutionConfiguration — every tunable OrderExecutionEngine/OrderMonitor
read, built once from Settings ("no hardcoded values"). Deliberately
mutable, same reasoning as every other *Configuration dataclass in this
codebase: POST /execution/config (if ever added) would mutate this in
place.

No "default broker" / "paper vs live" field here — that selection
already exists (TRADING_MODE, api/dependencies/broker.py's BrokerRegistry)
and this engine depends on IBroker via the exact same get_broker()
dependency every other engine uses. Duplicating broker selection here
would be exactly the "two parallel, unreconciled configs" problem this
step's own instructions warn against.
"""

from dataclasses import dataclass


@dataclass
class ExecutionConfiguration:
    retry_count: int
    retry_delay_seconds: float
    execution_timeout_seconds: float
    polling_interval_seconds: float
    history_max_size: int
