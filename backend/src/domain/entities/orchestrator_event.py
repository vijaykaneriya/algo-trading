"""
domain/entities/orchestrator_event.py

OrchestratorEvent — the orchestrator's own publication, using the exact
same one-dataclass-with-a-type-tag shape as every other *Event in this
codebase (TradeEvent, RiskEvent, ExecutionEvent, ...). This is an
ADDITIONAL event stream for orchestration-level occurrences (state
transitions, session changes, monitor lifecycle, health, recovery) — it
does not replace or wrap any existing engine's event system; those are
subscribed to, not re-emitted under a new type.
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


class OrchestratorEventType(str, Enum):
    STATE_CHANGED = "STATE_CHANGED"
    SESSION_CHANGED = "SESSION_CHANGED"
    MONITOR_STARTED = "MONITOR_STARTED"
    MONITOR_STOPPED = "MONITOR_STOPPED"
    RECOVERY_STARTED = "RECOVERY_STARTED"
    RECOVERY_COMPLETED = "RECOVERY_COMPLETED"
    HEALTH_CHECK_COMPLETED = "HEALTH_CHECK_COMPLETED"
    BROKER_CONNECTED = "BROKER_CONNECTED"
    BROKER_DISCONNECTED = "BROKER_DISCONNECTED"
    ENGINE_FAILURE = "ENGINE_FAILURE"
    TRADING_PAUSED = "TRADING_PAUSED"
    TRADING_RESUMED = "TRADING_RESUMED"


@dataclass(frozen=True, slots=True)
class OrchestratorEvent:
    event_type: OrchestratorEventType
    payload: dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
