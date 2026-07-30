"""
domain/entities/trading_mode.py

TradingMode — which IBroker implementation is currently active.

Read from configuration (TRADING_MODE env var), never hardcoded. The
active broker instance is selected from this value at the composition
root (api/dependencies/broker.py) — nothing in TradingEngine or IBroker
itself branches on this enum; they don't know it exists.
"""

from enum import Enum


class TradingMode(str, Enum):
    PAPER = "PAPER"
    LIVE = "LIVE"
