"""
api/v1/schemas/signal.py

Pydantic v2 schemas for the Signal Engine API.
"""

from datetime import datetime

from pydantic import BaseModel

from src.domain.entities.interval import CandleInterval
from src.domain.entities.signal import SignalType, StrategyResult


class SignalEvaluateRequest(BaseModel):
    """Request body for POST /signal/evaluate."""

    symbol: str
    exchange: str
    timeframe: CandleInterval
    strategy: str = "EMA_9_21_RSI_VWAP"
    from_date: datetime | None = None
    to_date: datetime | None = None


class SignalResponse(BaseModel):
    """Response body for POST /signal/evaluate."""

    signal: SignalType
    strategy: str
    symbol: str
    timeframe: CandleInterval
    timestamp: datetime
    reason: list[str]

    @classmethod
    def from_result(cls, result: StrategyResult) -> "SignalResponse":
        return cls(
            signal=result.signal.signal_type,
            strategy=result.strategy_name,
            symbol=result.signal.symbol,
            timeframe=result.signal.timeframe,
            timestamp=result.signal.timestamp,
            reason=result.signal.reason,
        )
