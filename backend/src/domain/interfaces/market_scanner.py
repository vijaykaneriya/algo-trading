"""
domain/interfaces/market_scanner.py

MarketScanner — what a future consumer (the Strategy Engine) depends on.
ScannerEngine is the only implementation today; the interface exists so
that dependency stays on an abstraction, matching IBroker/IRiskManager/
InstrumentProvider's pattern from every prior step.

"The Strategy Engine must never know how contracts were filtered" is
enforced structurally here: this interface exposes only get_candidates()
(the finished, ranked output) and get_statistics() (aggregate counts) —
it has no method that reveals filter internals, thresholds, or scoring
weights. A Strategy Engine coded against this interface literally cannot
ask "why was X rejected" through the contract it depends on; that detail
is only reachable via get_rejected(), a separate, explicitly diagnostic
method a Strategy Engine has no reason to call.
"""

from abc import ABC, abstractmethod
from collections.abc import Callable

from src.domain.entities.candidate_instrument import CandidateInstrument
from src.domain.entities.scanner_event import ScannerEvent
from src.domain.entities.scanner_result import ScannerResult
from src.domain.entities.scanner_statistics import ScannerStatistics

ScannerEventCallback = Callable[[ScannerEvent], None]


class MarketScanner(ABC):
    """Continuously turns a watchlist into a ranked list of high-quality candidate contracts."""

    @abstractmethod
    async def run(self, reason: str = "scheduled") -> ScannerResult:
        """Run the full pipeline once: fetch watchlist -> filter -> score -> rank -> publish events."""
        raise NotImplementedError

    @abstractmethod
    def get_candidates(self) -> list[CandidateInstrument]:
        """The current ranked, accepted candidate list (from the most recent run)."""
        raise NotImplementedError

    @abstractmethod
    def get_rejected(self) -> list[CandidateInstrument]:
        """Every instrument rejected in the most recent run, with rejected_filters populated."""
        raise NotImplementedError

    @abstractmethod
    def get_statistics(self) -> ScannerStatistics:
        """Aggregate counters across every run so far."""
        raise NotImplementedError

    @abstractmethod
    def on_event(self, callback: ScannerEventCallback) -> None:
        """Register a callback fired for every ScannerEvent."""
        raise NotImplementedError
