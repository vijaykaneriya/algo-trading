"""
domain/entities/candle.py

Pure business entity representing a single OHLCV candle.

No framework dependencies (no Pydantic, no FastAPI) — this is the shape
every technical indicator and strategy will consume in later steps.
API-layer schemas (api/v1/schemas/historical.py) convert to/from this.
"""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class Candle:
    """
    A single OHLCV (Open-High-Low-Close-Volume) candle.

    Attributes:
        timestamp: Candle open time (UTC).
        open: Opening price.
        high: Highest traded price during the candle.
        low: Lowest traded price during the candle.
        close: Closing price.
        volume: Traded volume during the candle.
    """

    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float

    def __post_init__(self) -> None:
        if self.high < self.low:
            raise ValueError(
                f"Candle at {self.timestamp.isoformat()} has high ({self.high}) "
                f"< low ({self.low})"
            )
        if self.volume < 0:
            raise ValueError(
                f"Candle at {self.timestamp.isoformat()} has negative volume ({self.volume})"
            )
