"""
services/scanner_filters/spread_filter.py

SpreadFilter — rejects contracts whose bid-ask spread, as a percentage
of LTP, exceeds the configured maximum. Missing bid/ask (e.g. the
scanner has only seen Ticker/Quote packets for this contract, which
carry no book depth — see ScannerMarketDataAdapter) is itself a
rejection reason when this filter is enabled: a spread that can't be
verified isn't a spread that passed.
"""

from src.domain.entities.candidate_instrument import CandidateInstrument, FilterResult
from src.domain.interfaces.scanner_filter import ScannerFilter
from src.services.scanner_context import ScannerContext


class SpreadFilter(ScannerFilter):
    @property
    def name(self) -> str:
        return "Spread Filter"

    def evaluate(self, candidate: CandidateInstrument, context: ScannerContext) -> FilterResult:
        config = context.config
        if not config.enable_spread_filter:
            return FilterResult(passed=True)

        if candidate.bid is None or candidate.ask is None:
            return FilterResult(passed=False, reason="Bid/ask unavailable — cannot verify spread")
        if candidate.ltp is None or candidate.ltp <= 0:
            return FilterResult(passed=False, reason="Invalid LTP — cannot verify spread")

        spread_percent = ((candidate.ask - candidate.bid) / candidate.ltp) * 100
        if spread_percent > config.max_spread_percent:
            return FilterResult(
                passed=False,
                reason=f"Spread {spread_percent:.2f}% exceeds maximum {config.max_spread_percent:.2f}%",
            )
        return FilterResult(passed=True)
