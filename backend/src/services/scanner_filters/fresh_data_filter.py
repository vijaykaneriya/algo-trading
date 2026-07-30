"""
services/scanner_filters/fresh_data_filter.py

FreshDataFilter — the last pipeline stage: rejects a candidate whose
data, however valid in shape (see MarketDataValidationFilter), is older
than config.max_data_age_seconds. Deliberately last in the pipeline
order (per the spec's exact stage sequence) so it's evaluated against
whatever timestamp the candidate actually carried through every prior
stage, unmodified.
"""

from src.domain.entities.candidate_instrument import CandidateInstrument, FilterResult
from src.domain.interfaces.scanner_filter import ScannerFilter
from src.services.scanner_context import ScannerContext


class FreshDataFilter(ScannerFilter):
    @property
    def name(self) -> str:
        return "Fresh Data Filter"

    def evaluate(self, candidate: CandidateInstrument, context: ScannerContext) -> FilterResult:
        config = context.config
        timestamp = candidate.timestamp
        if timestamp is None:
            return FilterResult(passed=False, reason="Missing timestamp")

        age_seconds = (context.now - timestamp).total_seconds()
        if age_seconds > config.max_data_age_seconds:
            return FilterResult(
                passed=False,
                reason=f"Data age {age_seconds:.1f}s exceeds maximum {config.max_data_age_seconds:.1f}s",
            )
        return FilterResult(passed=True)
