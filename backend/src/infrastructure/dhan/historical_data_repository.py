"""
infrastructure/dhan/historical_data_repository.py

Dhan-backed implementation of HistoricalDataRepository.

Translates a provider-agnostic fetch_candles() call into the correct Dhan
endpoint (daily vs intraday) and converts Dhan's parallel-array response
into typed Candle objects.

Dhan interval support (confirmed from DhanService / routes/dhan.py):
  - Daily candles:    POST /v2/charts/historical   (no interval param)
  - Intraday candles: POST /v2/charts/intraday      (interval: 1, 5, 15, or 60 minutes)
Dhan has no native 30-minute intraday interval, so THIRTY_MINUTE is
synthesized here by fetching 15-minute candles and merging consecutive pairs.
"""

from datetime import datetime, timezone

from src.api.v1.schemas.dhan import (
    DailyHistoricalRequest,
    HistoricalDataResponse,
    IntradayHistoricalRequest,
)
from src.domain.entities.candle import Candle
from src.domain.entities.interval import CandleInterval
from src.domain.interfaces.historical_data_repository import HistoricalDataRepository
from src.services.dhan_service import DhanService

# Exchange segments this module knows how to resolve to a Dhan instrument type.
# F&O / currency / commodity segments need an explicit instrument type
# (FUTIDX, OPTSTK, ...) that a plain symbol/exchange pair cannot express —
# out of scope for this step (equity + index historical data only).
EXCHANGE_TO_INSTRUMENT: dict[str, str] = {
    "NSE_EQ": "EQUITY",
    "BSE_EQ": "EQUITY",
    "IDX_I": "INDEX",
}

# Dhan intraday interval values it natively supports (minutes, as strings).
_DHAN_INTRADAY_INTERVAL: dict[CandleInterval, str] = {
    CandleInterval.ONE_MINUTE: "1",
    CandleInterval.FIVE_MINUTE: "5",
    CandleInterval.FIFTEEN_MINUTE: "15",
    CandleInterval.ONE_HOUR: "60",
}


class DhanHistoricalDataRepository(HistoricalDataRepository):
    """Fetches historical candles from Dhan via the existing DhanService."""

    def __init__(self, dhan_service: DhanService) -> None:
        self._dhan_service = dhan_service

    async def fetch_candles(
        self,
        *,
        symbol: str,
        exchange: str,
        interval: CandleInterval,
        from_date: datetime,
        to_date: datetime,
    ) -> list[Candle]:
        instrument = EXCHANGE_TO_INSTRUMENT.get(exchange)
        if instrument is None:
            raise ValueError(
                f"Exchange '{exchange}' is not supported by this endpoint yet "
                f"(supported: {', '.join(sorted(EXCHANGE_TO_INSTRUMENT))})"
            )

        if interval is CandleInterval.ONE_DAY:
            response = await self._fetch_daily(symbol, exchange, instrument, from_date, to_date)
            return _to_candles(response)

        if interval is CandleInterval.THIRTY_MINUTE:
            fifteen_min_response = await self._fetch_intraday(
                symbol, exchange, instrument, CandleInterval.FIFTEEN_MINUTE, from_date, to_date
            )
            return _resample(_to_candles(fifteen_min_response), factor=2)

        response = await self._fetch_intraday(symbol, exchange, instrument, interval, from_date, to_date)
        return _to_candles(response)

    async def _fetch_daily(
        self,
        symbol: str,
        exchange: str,
        instrument: str,
        from_date: datetime,
        to_date: datetime,
    ) -> HistoricalDataResponse:
        request = DailyHistoricalRequest(
            securityId=symbol,
            exchangeSegment=exchange,
            instrument=instrument,
            fromDate=from_date.strftime("%Y-%m-%d"),
            toDate=to_date.strftime("%Y-%m-%d"),
        )
        return await self._dhan_service.get_daily_historical(request)

    async def _fetch_intraday(
        self,
        symbol: str,
        exchange: str,
        instrument: str,
        interval: CandleInterval,
        from_date: datetime,
        to_date: datetime,
    ) -> HistoricalDataResponse:
        request = IntradayHistoricalRequest(
            securityId=symbol,
            exchangeSegment=exchange,
            instrument=instrument,
            interval=_DHAN_INTRADAY_INTERVAL[interval],
            fromDate=from_date.strftime("%Y-%m-%d %H:%M:%S"),
            toDate=to_date.strftime("%Y-%m-%d %H:%M:%S"),
        )
        return await self._dhan_service.get_intraday_historical(request)


def _to_candles(response: HistoricalDataResponse) -> list[Candle]:
    """Convert Dhan's parallel-array response into ordered Candle objects."""
    candles = [
        Candle(
            timestamp=datetime.fromtimestamp(ts, tz=timezone.utc),
            open=o,
            high=h,
            low=lo,
            close=c,
            volume=v,
        )
        for ts, o, h, lo, c, v in zip(
            response.timestamp,
            response.open,
            response.high,
            response.low,
            response.close,
            response.volume,
            strict=True,
        )
    ]
    candles.sort(key=lambda candle: candle.timestamp)
    return candles


def _resample(candles: list[Candle], *, factor: int) -> list[Candle]:
    """
    Merge consecutive groups of `factor` candles into one larger candle.

    Used to synthesize 30-minute candles from 15-minute candles (factor=2).
    A trailing group that doesn't fill a full `factor` candles is dropped —
    a partial bar would misrepresent the interval it claims to be.
    """
    merged: list[Candle] = []
    for i in range(0, len(candles) - factor + 1, factor):
        group = candles[i : i + factor]
        merged.append(
            Candle(
                timestamp=group[0].timestamp,
                open=group[0].open,
                high=max(c.high for c in group),
                low=min(c.low for c in group),
                close=group[-1].close,
                volume=sum(c.volume for c in group),
            )
        )
    return merged
