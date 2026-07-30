"""
domain/interfaces/expiry_source.py

ExpirySource — the Market Context Engine's only dependency on the
Instrument Selection Engine (Step 10.5), for expiry-day awareness. A
typing.Protocol, not an ABC, for the exact same reason as WatchlistSource
(Step 10.6, domain/interfaces/watchlist_source.py): InstrumentSelectionEngine
is frozen and declares no interface inheritance, so structural typing is
the only way to depend on "something with a get_current_expiry() method"
without modifying that file.

Deliberately narrower than WatchlistSource (Interface Segregation —
ContextAnalyzer has no use for get_watchlist() or get_current_atm(), so
it doesn't depend on a Protocol that includes them). The same concrete
InstrumentSelectionEngine instance satisfies both Protocols simultaneously
without any change to it — Python's structural typing allows one class to
satisfy any number of Protocols at once.
"""

from datetime import date
from typing import Protocol


class ExpirySource(Protocol):
    def get_current_expiry(self) -> date | None: ...
