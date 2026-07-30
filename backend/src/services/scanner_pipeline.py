"""
services/scanner_pipeline.py

ScannerPipeline — the Pipeline Pattern implementation: an ordered list
of ScannerFilter stages, run against one candidate at a time. Short-
circuits on the first failing stage, same reasoning as RiskManager
(Step 11): later stages assume earlier ones already passed (Spread
needs bid/ask that MarketDataValidation didn't reject on), and a caller
only needs the first blocking reason to act on, not an exhaustive list.

accepted_filters accumulates every stage name passed *before* the
failure (or all of them, on a full pass) — rejected_filters holds
exactly the one stage that failed. This is what makes the required
output fields "Validation Status / Accepted Filters / Rejected Filters"
meaningful per candidate, not just a single pass/fail bit.

The exact stage order (constructor argument, wired in
api/dependencies/scanner.py) must match the spec's pipeline diagram:
Market Data Validation -> Premium -> Volume -> Liquidity -> Spread ->
Price Movement -> Fresh Data.
"""

from src.domain.entities.candidate_instrument import CandidateInstrument, ValidationStatus
from src.domain.interfaces.scanner_filter import ScannerFilter
from src.services.scanner_context import ScannerContext


class ScannerPipeline:
    def __init__(self, filters: list[ScannerFilter]) -> None:
        if not filters:
            raise ValueError("ScannerPipeline requires at least one ScannerFilter")
        self._filters = filters

    def run(self, candidate: CandidateInstrument, context: ScannerContext) -> CandidateInstrument:
        for scanner_filter in self._filters:
            result = scanner_filter.evaluate(candidate, context)
            if not result.passed:
                candidate.rejected_filters.append(scanner_filter.name)
                candidate.validation_status = ValidationStatus.REJECTED
                return candidate
            candidate.accepted_filters.append(scanner_filter.name)

        candidate.validation_status = ValidationStatus.ACCEPTED
        return candidate
