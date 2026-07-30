"""
domain/entities/strategy_status.py

StrategyStatus is the operator-controlled lifecycle a strategy row can be
in — set only by the Enable/Disable/Pause/Resume actions (see
services/strategy_registry_service.py). StrategyHealth is never persisted;
it is recomputed on every read by cross-referencing a strategy's
StrategyStatus against whether StrategyManager actually has a live,
registered instance for it, so it reflects real reconciliation state
rather than a fabricated number.
"""

from enum import Enum


class StrategyStatus(str, Enum):
    INITIALIZING = "INITIALIZING"  # DB row exists, operator has never explicitly enabled/disabled it
    RUNNING = "RUNNING"
    PAUSED = "PAUSED"
    DISABLED = "DISABLED"
    WAITING = "WAITING"  # reserved for future session-awareness (e.g. RUNNING outside the trading session) —
    # StrategyRegistryService never assigns this today; no session-gating signal exists yet to compute it honestly


class StrategyHealth(str, Enum):
    HEALTHY = "HEALTHY"
    WARNING = "WARNING"
    ERROR = "ERROR"
    OFFLINE = "OFFLINE"
