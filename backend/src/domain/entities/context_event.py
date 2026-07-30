"""
domain/entities/context_event.py

ContextEvent — event-driven-design half of the Market Context Engine,
same one-dataclass-with-a-type-tag shape as InstrumentEvent (Step 10.5)
and ScannerEvent (Step 10.6).
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


class ContextEventType(str, Enum):
    CONTEXT_UPDATED = "CONTEXT_UPDATED"
    TREND_CHANGED = "TREND_CHANGED"
    VOLATILITY_CHANGED = "VOLATILITY_CHANGED"
    SESSION_CHANGED = "SESSION_CHANGED"
    TRADING_WINDOW_CHANGED = "TRADING_WINDOW_CHANGED"
    EXPIRY_CHANGED = "EXPIRY_CHANGED"


@dataclass(frozen=True, slots=True)
class ContextEvent:
    event_type: ContextEventType
    payload: dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
