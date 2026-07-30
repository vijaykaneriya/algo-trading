"""
domain/entities/timeframe.py

Supported candle timeframes for the live Candle Builder (CandleBuilder).

Deliberately separate from CandleInterval (domain/entities/interval.py),
which describes what Dhan's REST historical-data API can deliver. This
enum describes what CandleBuilder can *aggregate live ticks into* — an
unrelated constraint. Dhan's REST API has no 3-minute interval, but
CandleBuilder can build 3-minute candles from ticks just fine, since it's
only bucketing timestamps it already has in memory.
"""

from datetime import datetime, timedelta, timezone
from enum import Enum


class Timeframe(str, Enum):
    """A candle timeframe for live tick aggregation."""

    ONE_MINUTE = "1m"
    THREE_MINUTE = "3m"
    FIVE_MINUTE = "5m"
    FIFTEEN_MINUTE = "15m"
    THIRTY_MINUTE = "30m"
    ONE_HOUR = "1h"
    ONE_DAY = "1d"

    @property
    def duration(self) -> timedelta:
        return _DURATIONS[self]

    def bucket_start(self, timestamp: datetime) -> datetime:
        """
        Floor `timestamp` to the start of the candle bucket it belongs to.

        Buckets are aligned to UTC midnight, not to any specific exchange's
        session open time — there is no concept of a trading calendar in
        this module. For NSE (session 09:15–15:30 IST = 03:45–10:00 UTC),
        that's 225 minutes past UTC midnight, which divides evenly by 1,
        3, 5, and 15 — so those timeframes happen to line up with NSE's
        actual candle boundaries anyway. 30-minute and 1-hour buckets do
        NOT line up (225 / 30 = 7.5, 225 / 60 = 3.75): the first bucket of
        an NSE trading day will be a shorter, partial one. A future
        Session/Market-Calendar module would be the right place to add
        session-anchored bucketing; it's out of scope here.
        """
        if self is Timeframe.ONE_DAY:
            return timestamp.astimezone(timezone.utc).replace(
                hour=0, minute=0, second=0, microsecond=0
            )
        seconds = int(self.duration.total_seconds())
        epoch = int(timestamp.timestamp())
        floored = (epoch // seconds) * seconds
        return datetime.fromtimestamp(floored, tz=timezone.utc)


_DURATIONS: dict[Timeframe, timedelta] = {
    Timeframe.ONE_MINUTE: timedelta(minutes=1),
    Timeframe.THREE_MINUTE: timedelta(minutes=3),
    Timeframe.FIVE_MINUTE: timedelta(minutes=5),
    Timeframe.FIFTEEN_MINUTE: timedelta(minutes=15),
    Timeframe.THIRTY_MINUTE: timedelta(minutes=30),
    Timeframe.ONE_HOUR: timedelta(hours=1),
    Timeframe.ONE_DAY: timedelta(days=1),
}
