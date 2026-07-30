"""
domain/entities/expiry_context.py

ExpiryContext — whether today is a normal day, a weekly expiry, or a
monthly expiry, for whichever expiry the Instrument Selection Engine
(Step 10.5) currently has resolved. Deliberately sourced from that
engine's own get_current_expiry() (via the ExpirySource Protocol — see
domain/interfaces/expiry_source.py) rather than recomputing NSE's expiry
calendar independently: that engine already resolves real expiry dates
from Dhan's option-chain API, and duplicating that logic here would risk
the two engines silently disagreeing about what "today's expiry" means.

Monthly vs weekly is derived, not hardcoded to a specific weekday
(NSE has changed which weekday is expiry day more than once) — see
services/context_analyzer.py::_classify_expiry for the actual rule.
"""

from dataclasses import dataclass
from datetime import date
from enum import Enum


class ExpiryContextType(str, Enum):
    NORMAL_DAY = "NORMAL_DAY"
    WEEKLY_EXPIRY = "WEEKLY_EXPIRY"
    MONTHLY_EXPIRY = "MONTHLY_EXPIRY"


@dataclass(frozen=True, slots=True)
class ExpiryContext:
    expiry_type: ExpiryContextType
    expiry_date: date | None
    days_to_expiry: int | None
