"""
services/underlying_price_provider.py

UnderlyingPriceProvider — tracks the freshest known spot price for the
underlying, from whichever source reported it last.

Two independent sources feed this, deliberately unified into one
"whoever's freshest wins" model rather than a fixed fallback chain:
  - OptionChainManager already receives the underlying's last_price on
    every option-chain fetch (free — no extra API call) and reports it
    here after each build_instruments() call, satisfying the spec's
    30-second-or-so cadence with zero additional cost.
  - If a live WebSocket tick feed for the underlying is separately wired
    in (via a tick adapter calling update_price with source="websocket"),
    it naturally updates far more often, satisfying the tighter 5-second
    spot-refresh target — without this class needing to know a feed
    exists at all.
"""

from datetime import datetime, timezone


class UnderlyingPriceProvider:
    def __init__(self) -> None:
        self._price: float | None = None
        self._last_updated: datetime | None = None
        self._source: str | None = None

    def update_price(self, price: float, source: str) -> None:
        self._price = price
        self._last_updated = datetime.now(timezone.utc)
        self._source = source

    def get_current_price(self) -> float | None:
        return self._price

    def get_source(self) -> str | None:
        return self._source

    def is_stale(self, max_age_seconds: float) -> bool:
        if self._last_updated is None:
            return True
        return (datetime.now(timezone.utc) - self._last_updated).total_seconds() > max_age_seconds
