"""
domain/entities/trade_event.py

TradeEvent — the Trade Management Engine's event system, added in this
enhancement step. Every other engine built since Instrument Selection
already has one of these; TradeManagementEngine was the last one
without it. Same one-dataclass-with-a-type-tag shape as every other
*Event in this codebase — reusing the existing pattern exactly, not
inventing a second event framework, per this step's own instructions.
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


class TradeEventType(str, Enum):
    TRADE_OPENED = "TRADE_OPENED"
    TRADE_UPDATED = "TRADE_UPDATED"
    MTM_UPDATED = "MTM_UPDATED"
    TRAILING_STOP_UPDATED = "TRAILING_STOP_UPDATED"
    TARGET_HIT = "TARGET_HIT"
    STOP_LOSS_HIT = "STOP_LOSS_HIT"
    PARTIAL_EXIT = "PARTIAL_EXIT"
    TRADE_CLOSED = "TRADE_CLOSED"
    TRADE_RECOVERED = "TRADE_RECOVERED"
    TRADE_ARCHIVED = "TRADE_ARCHIVED"


@dataclass(frozen=True, slots=True)
class TradeEvent:
    event_type: TradeEventType
    payload: dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
