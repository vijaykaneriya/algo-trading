"""
domain/entities/interval.py

Supported candle intervals for historical market data requests.

Kept as a domain value object (not tied to Dhan's specific API interval
values) so the service layer and future indicator modules depend only
on this stable set — infrastructure adapters translate to/from
whatever a given data provider actually supports.
"""

from datetime import timedelta
from enum import Enum


class CandleInterval(str, Enum):
    """A candle timeframe. String values are the public API representation."""

    ONE_MINUTE = "1m"
    FIVE_MINUTE = "5m"
    FIFTEEN_MINUTE = "15m"
    THIRTY_MINUTE = "30m"
    ONE_HOUR = "1h"
    ONE_DAY = "1d"

    @property
    def is_intraday(self) -> bool:
        return self is not CandleInterval.ONE_DAY

    @property
    def duration(self) -> timedelta:
        """Wall-clock length of one candle — used to tell a closed candle from a still-forming one."""
        return _DURATIONS[self]


_DURATIONS: dict[CandleInterval, timedelta] = {
    CandleInterval.ONE_MINUTE: timedelta(minutes=1),
    CandleInterval.FIVE_MINUTE: timedelta(minutes=5),
    CandleInterval.FIFTEEN_MINUTE: timedelta(minutes=15),
    CandleInterval.THIRTY_MINUTE: timedelta(minutes=30),
    CandleInterval.ONE_HOUR: timedelta(hours=1),
    CandleInterval.ONE_DAY: timedelta(days=1),
}
