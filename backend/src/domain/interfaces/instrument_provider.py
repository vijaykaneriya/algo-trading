"""
domain/interfaces/instrument_provider.py

InstrumentProvider — the abstraction OptionChainManager and
ExpiryResolver depend on, never DhanInstrumentProvider by name. Same
Dependency Inversion this codebase has used for every external
integration since IBroker (Step 10): a future non-Dhan data source
implements this same contract and nothing above it changes.

Deliberately returns raw, provider-shaped data (expiry date strings,
a strike -> {ce, pe} mapping) rather than already-built InstrumentMetadata
— turning a raw quote into InstrumentMetadata is OptionChainManager's job
(it knows about lot size defaults, trading symbol construction, monitor
range), not the provider's. The provider's only job is "get me the data,
however the exchange integration needs to fetch it."
"""

from abc import ABC, abstractmethod
from datetime import date


class InstrumentProvider(ABC):
    """Fetches raw underlying/option-chain data from a market data source."""

    @abstractmethod
    async def get_expiry_list(self, underlying_scrip: int, underlying_segment: str) -> list[date]:
        """Every available expiry date for this underlying, as reported by the exchange/broker."""
        raise NotImplementedError

    @abstractmethod
    async def get_option_chain(self, underlying_scrip: int, underlying_segment: str, expiry: date) -> dict:
        """
        Raw option chain for one expiry: {"last_price": <underlying spot>,
        "strikes": {<strike>: {"ce": {...}, "pe": {...}}}}. Kept as a plain
        dict (not a typed model) at the interface boundary — the concrete
        shape is provider-specific; OptionChainManager is what imposes
        meaning on it for this specific provider.
        """
        raise NotImplementedError
