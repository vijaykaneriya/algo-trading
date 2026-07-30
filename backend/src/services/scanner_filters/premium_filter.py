"""
services/scanner_filters/premium_filter.py

PremiumFilter — rejects contracts whose LTP falls outside the configured
[min_premium, max_premium] band. No enable toggle in the spec's
configuration list — premium range is the scanner's most fundamental
quality gate (Step 10.5's watchlist already applies a similar filter at
the instrument-selection level, but a contract's premium drifts
continuously with the market, so the scanner re-checks it against live
data on every scan rather than trusting a stale snapshot).
"""

from src.domain.entities.candidate_instrument import CandidateInstrument, FilterResult
from src.domain.interfaces.scanner_filter import ScannerFilter
from src.services.scanner_context import ScannerContext


class PremiumFilter(ScannerFilter):
    @property
    def name(self) -> str:
        return "Premium Filter"

    def evaluate(self, candidate: CandidateInstrument, context: ScannerContext) -> FilterResult:
        ltp = candidate.ltp
        config = context.config
        if ltp < config.min_premium or ltp > config.max_premium:
            return FilterResult(
                passed=False,
                reason=f"Premium {ltp:.2f} outside [{config.min_premium:.2f}, {config.max_premium:.2f}]",
            )
        return FilterResult(passed=True)
