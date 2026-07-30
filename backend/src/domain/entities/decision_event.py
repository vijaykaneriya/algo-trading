"""
domain/entities/decision_event.py

DecisionEvent — event-driven-design half of the Decision Engine, same
one-dataclass-with-a-type-tag shape as InstrumentEvent/ScannerEvent/ContextEvent.
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


class DecisionEventType(str, Enum):
    DECISION_CREATED = "DECISION_CREATED"
    DECISION_APPROVED = "DECISION_APPROVED"
    DECISION_REJECTED = "DECISION_REJECTED"
    DECISION_UPDATED = "DECISION_UPDATED"
    DECISION_EXPIRED = "DECISION_EXPIRED"


@dataclass(frozen=True, slots=True)
class DecisionEvent:
    event_type: DecisionEventType
    payload: dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
