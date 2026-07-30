"""
services/context_time_utils.py

Shared IST wall-clock conversion for MarketSessionAnalyzer — the same
fixed UTC+5:30 conversion as services/risk_rules/_time_utils.py (India
has no DST, so a fixed offset is exact there too), duplicated rather
than imported: that module's own docstring states it is "not part of
the public API; imported only by sibling rule modules" inside
services/risk_rules/. Reaching into it from here would couple the
Market Context Engine to Risk Management Engine internals — one of the
"Do NOT modify" engines — for five lines of arithmetic. Respecting the
module boundary that file already declares is worth the small
duplication.
"""

from datetime import date, datetime, time, timedelta, timezone

_IST_OFFSET = timedelta(hours=5, minutes=30)


def ist_time_and_weekday(dt: datetime) -> tuple[time, int]:
    """Returns (wall-clock time, weekday — Mon=0..Sun=6) in IST for an aware datetime."""
    ist_instant = dt.astimezone(timezone.utc) + _IST_OFFSET
    return ist_instant.time(), ist_instant.weekday()


def ist_date(dt: datetime) -> date:
    """The calendar date in IST for an aware datetime (a UTC evening tick can already be IST's next day)."""
    return (dt.astimezone(timezone.utc) + _IST_OFFSET).date()
