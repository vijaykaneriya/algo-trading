"""
domain/entities/instrument_metadata.py

InstrumentMetadata — everything about one option contract this engine
tracks. Reuses OptionType (CE/PE) from domain/entities/position.py
rather than redefining it — same enum values, same meaning, one source
of truth for "what is a call/put" across the whole codebase.

trading_symbol is a human-readable label this engine builds itself
(e.g. "NIFTY-2024-10-31-24350-CE") for logging/display — it is NOT
authoritative. security_id, taken directly from Dhan's option-chain
response, is what every downstream consumer (subscriptions, a future
order) must actually use. There is still no instrument master in this
codebase; this module doesn't need one, because Dhan's option-chain API
already returns the real security_id per contract.
"""

from dataclasses import dataclass
from datetime import date, datetime
from enum import Enum

from src.domain.entities.position import OptionType


class InstrumentStatus(str, Enum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"
    EXPIRED = "EXPIRED"


class SubscriptionStatus(str, Enum):
    SUBSCRIBED = "SUBSCRIBED"
    UNSUBSCRIBED = "UNSUBSCRIBED"


@dataclass(slots=True)
class InstrumentMetadata:
    """One option contract, fully described. Mutated in place as status/price change."""

    exchange: str
    underlying: str
    expiry: date
    strike: float
    option_type: OptionType
    trading_symbol: str
    security_id: str
    lot_size: int
    tick_size: float
    instrument_token: str | None
    status: InstrumentStatus
    subscription_status: SubscriptionStatus
    last_updated: datetime
    last_price: float | None = None

    @property
    def key(self) -> str:
        """Unique identity for this contract — used for dedup and watchlist diffing."""
        return f"{self.underlying}:{self.expiry.isoformat()}:{self.strike}:{self.option_type.value}"
