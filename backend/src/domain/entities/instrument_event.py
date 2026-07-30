"""
domain/entities/instrument_event.py

InstrumentEvent — the event-driven-design half of this module. One
dataclass with a type tag rather than seven separate classes: every
consumer (a route computing a WebSocket push, a log line, a future
Strategy Engine listener) wants the same shape (type, payload, when),
just different payloads — seven near-identical classes would only add
import surface, not clarity.
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


class InstrumentEventType(str, Enum):
    WATCHLIST_CREATED = "WATCHLIST_CREATED"
    WATCHLIST_UPDATED = "WATCHLIST_UPDATED"
    INSTRUMENT_ADDED = "INSTRUMENT_ADDED"
    INSTRUMENT_REMOVED = "INSTRUMENT_REMOVED"
    EXPIRY_CHANGED = "EXPIRY_CHANGED"
    ATM_CHANGED = "ATM_CHANGED"
    SUBSCRIPTION_UPDATED = "SUBSCRIPTION_UPDATED"


@dataclass(frozen=True, slots=True)
class InstrumentEvent:
    event_type: InstrumentEventType
    payload: dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
