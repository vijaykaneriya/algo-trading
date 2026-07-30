"""
api/v1/schemas/indicator.py

Pydantic v2 schemas for the Technical Indicator API.
Converts between domain indicator entities and JSON — the domain layer
itself never imports Pydantic.
"""

from datetime import datetime

from pydantic import BaseModel

from src.domain.entities.indicator import IndicatorPoint, MACDPoint
from src.domain.entities.interval import CandleInterval


class IndicatorPointSchema(BaseModel):
    """JSON representation of a single-value indicator point (SMA/EMA/RSI/ATR/VWAP)."""

    timestamp: datetime
    value: float

    @classmethod
    def from_domain(cls, point: IndicatorPoint) -> "IndicatorPointSchema":
        return cls(timestamp=point.timestamp, value=point.value)


class IndicatorResponse(BaseModel):
    """Response body for /indicator/sma, /ema, /rsi, /atr, /vwap."""

    symbol: str
    exchange: str
    interval: CandleInterval
    indicator: str
    count: int
    points: list[IndicatorPointSchema]

    @classmethod
    def build(
        cls,
        *,
        symbol: str,
        exchange: str,
        interval: CandleInterval,
        indicator: str,
        points: list[IndicatorPoint],
    ) -> "IndicatorResponse":
        schemas = [IndicatorPointSchema.from_domain(p) for p in points]
        return cls(
            symbol=symbol,
            exchange=exchange,
            interval=interval,
            indicator=indicator,
            count=len(schemas),
            points=schemas,
        )


class MACDPointSchema(BaseModel):
    """JSON representation of a single MACD point."""

    timestamp: datetime
    macd: float
    signal: float
    histogram: float

    @classmethod
    def from_domain(cls, point: MACDPoint) -> "MACDPointSchema":
        return cls(timestamp=point.timestamp, macd=point.macd, signal=point.signal, histogram=point.histogram)


class MACDResponse(BaseModel):
    """Response body for /indicator/macd."""

    symbol: str
    exchange: str
    interval: CandleInterval
    indicator: str
    count: int
    points: list[MACDPointSchema]

    @classmethod
    def build(
        cls,
        *,
        symbol: str,
        exchange: str,
        interval: CandleInterval,
        indicator: str,
        points: list[MACDPoint],
    ) -> "MACDResponse":
        schemas = [MACDPointSchema.from_domain(p) for p in points]
        return cls(
            symbol=symbol,
            exchange=exchange,
            interval=interval,
            indicator=indicator,
            count=len(schemas),
            points=schemas,
        )
