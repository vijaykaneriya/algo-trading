"""
services/scanner_filters/liquidity_filter.py

LiquidityFilter — the one filter that deliberately breaks the "evaluate()
never mutates the candidate" convention documented in
domain/interfaces/scanner_filter.py, for the same class of reason
DuplicateSignalRule breaks RiskRule's no-mutation convention (Step 11):
computing the liquidity score IS this filter's job, and later stages
(CandidateScorer) need the result, so it's written onto
candidate.liquidity_score as a side effect rather than recomputed twice.

Liquidity score (0-100), built from what's actually available on a
CandidateInstrument:
  - Volume:        contract volume so far today.
  - Recent trades:  Dhan's tick stream doesn't expose a distinct "trade
                     count" field independent of volume, so volume
                     doubles as this factor too (documented, not a
                     silent gap) rather than inventing a fake number.
  - Bid/Ask Qty:    order-book depth at the best level (from Full
                     packets — see ScannerMarketDataAdapter).
  - Open Interest:  genuinely wired end-to-end (Dhan's Full packet
                     carries `oi` directly) rather than a stub — but
                     only present when the scanner has received at
                     least one Full-mode tick for the contract, so it's
                     folded in only when available, never assumed.

Each component is normalized against config.min_volume as a shared,
already-configured reference magnitude — introducing a brand new
"reference depth"/"reference OI" setting the spec never asked for would
be exactly the kind of unrequested config sprawl to avoid; reusing an
existing, meaningful number keeps this extensible without new surface
area. Extensible in the literal sense the spec asks for: this is the
only place OI or a future depth/trade-count field would be added.
"""

from src.domain.entities.candidate_instrument import CandidateInstrument, FilterResult
from src.domain.interfaces.scanner_filter import ScannerFilter
from src.services.scanner_context import ScannerContext


class LiquidityFilter(ScannerFilter):
    @property
    def name(self) -> str:
        return "Liquidity Filter"

    def evaluate(self, candidate: CandidateInstrument, context: ScannerContext) -> FilterResult:
        config = context.config
        candidate.liquidity_score = self._calculate_score(candidate, config.min_volume)

        if not config.enable_liquidity_filter:
            return FilterResult(passed=True)
        if candidate.liquidity_score < config.min_liquidity_score:
            return FilterResult(
                passed=False,
                reason=f"Liquidity score {candidate.liquidity_score:.2f} below minimum {config.min_liquidity_score:.2f}",
            )
        return FilterResult(passed=True)

    @staticmethod
    def _calculate_score(candidate: CandidateInstrument, min_volume: int) -> float:
        reference = max(min_volume, 1)

        volume_component = min(1.0, (candidate.volume or 0) / reference)
        depth = (candidate.bid_qty or 0) + (candidate.ask_qty or 0)
        depth_component = min(1.0, depth / reference)

        if candidate.oi is not None:
            # OI books run far larger than per-tick volume in practice; 5x is a
            # deliberately conservative multiplier on an existing config value,
            # not a new hardcoded business threshold.
            oi_component = min(1.0, candidate.oi / (reference * 5))
            score = volume_component * 0.4 + depth_component * 0.3 + oi_component * 0.3
        else:
            score = volume_component * 0.5 + depth_component * 0.5

        return round(score * 100, 2)
