"""
services/scanner_filters/market_data_validation_filter.py

MarketDataValidationFilter — the first pipeline stage: is this
candidate's data even usable? Everything downstream (Premium, Volume,
Liquidity, Spread, Price Movement) assumes ltp/volume are present, so
this stage gates *presence and validity*, not staleness by threshold —
that distinct concern belongs to FreshDataFilter (last stage), which
checks *age* against a configurable limit. Splitting them means neither
duplicates the other: this filter would reject a candidate with a
completely missing/null timestamp; FreshDataFilter rejects a candidate
whose (perfectly valid) timestamp is simply too old.

Always runs — unlike Liquidity/Spread/Volume, there's no
enable_market_data_validation_filter toggle, because disabling basic
data-integrity checks was never in the spec's configurable-toggle list
and turning it off would let every later filter crash or silently
misbehave on missing data.
"""

from datetime import timedelta

from src.domain.entities.candidate_instrument import CandidateInstrument, FilterResult
from src.domain.entities.instrument_metadata import InstrumentStatus
from src.domain.interfaces.scanner_filter import ScannerFilter
from src.services.scanner_context import ScannerContext

_CLOCK_SKEW_TOLERANCE_SECONDS = 5.0


class MarketDataValidationFilter(ScannerFilter):
    @property
    def name(self) -> str:
        return "Market Data Validation"

    def evaluate(self, candidate: CandidateInstrument, context: ScannerContext) -> FilterResult:
        if candidate.status != InstrumentStatus.ACTIVE:
            return FilterResult(passed=False, reason=f"Inactive contract (status={candidate.status.value})")
        if candidate.ltp is None:
            return FilterResult(passed=False, reason="Missing LTP")
        if candidate.volume is None:
            return FilterResult(passed=False, reason="Missing volume")
        if candidate.timestamp is None:
            return FilterResult(passed=False, reason="Missing timestamp")
        if candidate.timestamp > context.now + timedelta(seconds=_CLOCK_SKEW_TOLERANCE_SECONDS):
            return FilterResult(passed=False, reason="Invalid timestamp (in the future)")
        return FilterResult(passed=True)
