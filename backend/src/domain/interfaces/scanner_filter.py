"""
domain/interfaces/scanner_filter.py

ScannerFilter — the Strategy pattern applied to the scan pipeline,
exactly mirroring RiskRule (domain/interfaces/risk_rule.py). ScannerPipeline
depends only on this abstraction; adding an 8th filter later means
writing one new class and inserting it into the ordered list ScannerPipeline
is built with (services/dependencies/scanner.py) — the pipeline's
execution loop never changes (Open/Closed).

evaluate() must stay a pure predicate against ONE candidate + the shared
ScannerContext for that run — no filter mutates another filter's state,
and no filter reaches outside what ScannerContext hands it (config,
cache, current ATM, "now"). ScannerContext is passed in a
TYPE_CHECKING-guarded import purely to avoid a runtime circular import
(scanner_context.py sits in services/, which itself may import filters
transitively via the pipeline wiring) — see the same pattern in
scanner_pipeline.py.
"""

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

from src.domain.entities.candidate_instrument import CandidateInstrument, FilterResult

if TYPE_CHECKING:
    from src.services.scanner_context import ScannerContext


class ScannerFilter(ABC):
    """One independent, configurable pipeline stage."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Unique filter name (e.g. 'Premium Filter') — surfaced directly in accepted/rejected_filters."""
        raise NotImplementedError

    @abstractmethod
    def evaluate(self, candidate: CandidateInstrument, context: "ScannerContext") -> FilterResult:
        """Pure evaluation against one candidate. May read/record via context.cache but must not mutate candidate."""
        raise NotImplementedError
