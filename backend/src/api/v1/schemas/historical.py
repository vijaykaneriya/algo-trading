"""
api/v1/schemas/historical.py

Pydantic v2 schemas for the Historical Market Data API.
Converts between the domain Candle entity and JSON — the domain layer
itself never imports Pydantic.
"""

from datetime import datetime

from pydantic import BaseModel

from src.domain.entities.candle import Candle
from src.domain.entities.interval import CandleInterval


class CandleSchema(BaseModel):
    """JSON representation of a single OHLCV candle."""

    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float

    @classmethod
    def from_domain(cls, candle: Candle) -> "CandleSchema":
        return cls(
            timestamp=candle.timestamp,
            open=candle.open,
            high=candle.high,
            low=candle.low,
            close=candle.close,
            volume=candle.volume,
        )


class HistoricalCandlesResponse(BaseModel):
    """Response body for GET /history and GET /history/{symbol}."""

    symbol: str
    exchange: str
    interval: CandleInterval
    count: int
    candles: list[CandleSchema]

    @classmethod
    def build(
        cls,
        *,
        symbol: str,
        exchange: str,
        interval: CandleInterval,
        candles: list[Candle],
    ) -> "HistoricalCandlesResponse":
        schemas = [CandleSchema.from_domain(c) for c in candles]
        return cls(
            symbol=symbol,
            exchange=exchange,
            interval=interval,
            count=len(schemas),
            candles=schemas,
        )
