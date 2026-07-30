"""
domain/entities/indicator.py

Pure result entities for the Technical Indicator Engine.

No framework dependencies — every calculator (present and future) produces
these types, and IndicatorService / API schemas only ever convert to/from
these. Two shapes cover every indicator required in this step:
  - IndicatorPoint: a single value per timestamp (SMA, EMA, RSI, ATR, VWAP)
  - MACDPoint: three parallel values per timestamp (MACD line, signal, histogram)
"""

from dataclasses import dataclass
from datetime import datetime
from enum import Enum


class IndicatorType(str, Enum):
    """Indicators supported by IndicatorService."""

    SMA = "SMA"
    EMA = "EMA"
    RSI = "RSI"
    MACD = "MACD"
    VWAP = "VWAP"
    ATR = "ATR"


@dataclass(frozen=True, slots=True)
class IndicatorPoint:
    """One (timestamp, value) point — the shape for SMA, EMA, RSI, ATR, VWAP."""

    timestamp: datetime
    value: float


@dataclass(frozen=True, slots=True)
class MACDPoint:
    """One MACD point — MACD line, signal line, and histogram share a timestamp."""

    timestamp: datetime
    macd: float
    signal: float
    histogram: float
