"""
domain/interfaces/watchlist_source.py

WatchlistSource — the Market Scanner's only dependency on the Instrument
Selection Engine (Step 10.5). A typing.Protocol, not an ABC, on purpose:
InstrumentSelectionEngine (services/instrument_selection_engine.py) is a
frozen module this step must not modify, and it does not inherit from
any interface today. A Protocol gives Dependency Inversion here via
*structural* typing — InstrumentSelectionEngine already exposes exactly
these three methods with these signatures, so it satisfies this Protocol
automatically, with zero changes to that file. ScannerEngine depends on
WatchlistSource, never on the concrete InstrumentSelectionEngine class,
which is what makes "the scanner must not modify the Instrument
Selection Engine" true at the type level, not just by convention.
"""

from datetime import date
from typing import Protocol

from src.domain.entities.instrument_metadata import InstrumentMetadata


class WatchlistSource(Protocol):
    def get_watchlist(self) -> list[InstrumentMetadata]: ...

    def get_current_atm(self) -> float | None: ...

    def get_current_expiry(self) -> date | None: ...
