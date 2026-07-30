"""
domain/interfaces/market_context_provider.py

MarketContextProvider — what a future consumer (the Strategy Engine)
depends on to read "is the market suitable for evaluation right now,"
without depending on the concrete MarketContextEngine class, its
analyzers, or its scoring internals. A typing.Protocol rather than an
ABC: MarketContextEngine (services/market_context_engine.py) is a plain
orchestrator class in this step, mirroring InstrumentSelectionEngine's
own precedent from Step 10.5 (no separate ABC there either, since the
spec named only one class for that engine) — the Protocol here exists
purely so a FUTURE Strategy Engine can depend on this narrow surface
without needing MarketContextEngine to declare any inheritance today.

get_current() returning None is a legitimate, expected state (no
refresh() has run yet, e.g. immediately after a cold start) — callers
must handle it, not assume a snapshot always exists.
"""

from typing import Protocol

from src.domain.entities.context_snapshot import ContextSnapshot


class MarketContextProvider(Protocol):
    def get_current(self) -> ContextSnapshot | None: ...
