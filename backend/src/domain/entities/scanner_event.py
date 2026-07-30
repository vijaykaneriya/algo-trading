"""
domain/entities/scanner_event.py

ScannerEvent — event-driven-design half of the Market Scanner, same
one-dataclass-with-a-type-tag shape as InstrumentEvent (Step 10.5).
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


class ScannerEventType(str, Enum):
    CANDIDATE_ACCEPTED = "CANDIDATE_ACCEPTED"
    CANDIDATE_REJECTED = "CANDIDATE_REJECTED"
    SCANNER_COMPLETED = "SCANNER_COMPLETED"
    SCANNER_UPDATED = "SCANNER_UPDATED"
    WATCHLIST_PROCESSED = "WATCHLIST_PROCESSED"


@dataclass(frozen=True, slots=True)
class ScannerEvent:
    event_type: ScannerEventType
    payload: dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
