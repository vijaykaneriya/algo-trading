"""
domain/entities/risk_event.py

RiskEvent — event-driven-design half of the Risk Management Engine,
added in Step 10.9 (Step 11 had no event system at all — every other
engine built since Step 10.5 already has one; this closes that gap).
Same one-dataclass-with-a-type-tag shape as every other *Event in this
codebase.

RISK_WARNING / MARGIN_LOW fire on approaching-but-not-yet-breached
thresholds (see RiskManagerConfig's *_warning_threshold_percent fields
and RiskManager._check_warnings) — distinct from RISK_LIMIT_REACHED,
which fires when a hard configured cap was the actual rejection reason.
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


class RiskEventType(str, Enum):
    RISK_APPROVED = "RISK_APPROVED"
    RISK_REJECTED = "RISK_REJECTED"
    RISK_WARNING = "RISK_WARNING"
    RISK_LIMIT_REACHED = "RISK_LIMIT_REACHED"
    MARGIN_LOW = "MARGIN_LOW"
    DAILY_LIMIT_REACHED = "DAILY_LIMIT_REACHED"


@dataclass(frozen=True, slots=True)
class RiskEvent:
    event_type: RiskEventType
    payload: dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
