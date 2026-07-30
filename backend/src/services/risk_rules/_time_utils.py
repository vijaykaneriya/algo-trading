"""
services/risk_rules/_time_utils.py

Shared IST wall-clock conversion for TradingHoursRule and MarketStatusRule.

NSE's trading calendar is IST-based (UTC+5:30, no DST — India has none),
so a plain fixed offset is exact, not an approximation. Not part of the
public API; imported only by sibling rule modules.
"""

from datetime import datetime, time, timedelta, timezone

_IST_OFFSET = timedelta(hours=5, minutes=30)


def ist_time_and_weekday(dt: datetime) -> tuple[time, int]:
    """Returns (wall-clock time, weekday — Mon=0..Sun=6) in IST for an aware datetime."""
    ist_instant = dt.astimezone(timezone.utc) + _IST_OFFSET
    return ist_instant.time(), ist_instant.weekday()
