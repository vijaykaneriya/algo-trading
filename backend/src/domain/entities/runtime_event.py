"""
domain/entities/runtime_event.py

LiveStrategyRuntime's own event system. No unified EventBus exists
anywhere in this codebase (confirmed by exhaustive grep) — 8 engines each
independently implement their own on_event()/callback-list pattern (see
trade_event.py's own docstring). Same one-dataclass-with-a-type-tag shape
as TradeEvent/TradeEventType — reusing the existing convention exactly,
not inventing a second event framework.
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


class RuntimeEventType(str, Enum):
    STRATEGY_REGISTERED = "STRATEGY_REGISTERED"
    STRATEGY_STARTED = "STRATEGY_STARTED"
    STRATEGY_PAUSED = "STRATEGY_PAUSED"
    STRATEGY_RESUMED = "STRATEGY_RESUMED"
    STRATEGY_STOPPED = "STRATEGY_STOPPED"
    STRATEGY_EVALUATED = "STRATEGY_EVALUATED"
    SIGNAL_GENERATED = "SIGNAL_GENERATED"
    STRATEGY_ERROR = "STRATEGY_ERROR"
    STRATEGY_RECOVERED = "STRATEGY_RECOVERED"


@dataclass(frozen=True, slots=True)
class RuntimeEvent:
    event_type: RuntimeEventType
    payload: dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
