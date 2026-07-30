"""
domain/entities/execution_event.py

ExecutionEvent — event-driven-design half of the Order Execution Engine,
same one-dataclass-with-a-type-tag shape as every other *Event in this
codebase (InstrumentEvent, ScannerEvent, ContextEvent, DecisionEvent,
RiskEvent) — reusing the existing pattern exactly, not inventing a
second event framework.
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


class ExecutionEventType(str, Enum):
    ORDER_SUBMITTED = "ORDER_SUBMITTED"
    ORDER_ACCEPTED = "ORDER_ACCEPTED"
    ORDER_FILLED = "ORDER_FILLED"
    ORDER_PARTIALLY_FILLED = "ORDER_PARTIALLY_FILLED"
    ORDER_CANCELLED = "ORDER_CANCELLED"
    ORDER_REJECTED = "ORDER_REJECTED"
    ORDER_FAILED = "ORDER_FAILED"
    ORDER_TIMEOUT = "ORDER_TIMEOUT"


@dataclass(frozen=True, slots=True)
class ExecutionEvent:
    event_type: ExecutionEventType
    payload: dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
