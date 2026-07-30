"""
services/scanner_filters/price_movement_filter.py

PriceMovementFilter — the one other filter (besides LiquidityFilter)
that has a side effect: it records the current (price, timestamp) into
ScannerCache's rolling price history for this candidate, because
"no movement" and "spike" are both comparisons against history a single
snapshot cannot make on its own. Always runs — the spec's configurable-
toggle list names only Liquidity/Spread/Volume, so this stays a
permanent data-quality gate like MarketDataValidationFilter, tunable
only via its two thresholds (no_movement_duration_seconds,
price_spike_percent), never fully disabled.

Two independent checks:
  - Spike: percentage change vs the immediately preceding recorded tick.
    Runs first because a spike is detectable from just the last sample —
    no need to wait for a full history window.
  - No movement: the whole observed history buffer (bounded, see
    ScannerCache) spans at least no_movement_duration_seconds and every
    recorded price in it is identical. A contract only just added to the
    watchlist naturally passes this (its span hasn't reached the
    threshold yet) rather than being unfairly flagged as "stuck."
"""

from src.domain.entities.candidate_instrument import CandidateInstrument, FilterResult
from src.domain.interfaces.scanner_filter import ScannerFilter
from src.services.scanner_context import ScannerContext


class PriceMovementFilter(ScannerFilter):
    @property
    def name(self) -> str:
        return "Price Movement Filter"

    def evaluate(self, candidate: CandidateInstrument, context: ScannerContext) -> FilterResult:
        config = context.config
        key = candidate.key
        ltp = candidate.ltp
        timestamp = candidate.timestamp or context.now

        if ltp is None or ltp <= 0:
            return FilterResult(passed=False, reason="Invalid tick (non-positive price)")

        history = context.cache.get_price_history(key)
        if history:
            prev_price, _ = history[-1]
            if prev_price > 0:
                pct_change = abs(ltp - prev_price) / prev_price * 100
                if pct_change > config.price_spike_percent:
                    context.cache.record_price(key, ltp, timestamp)
                    return FilterResult(
                        passed=False,
                        reason=f"Price spike {pct_change:.2f}% exceeds {config.price_spike_percent:.2f}%",
                    )

        context.cache.record_price(key, ltp, timestamp)
        history = context.cache.get_price_history(key)

        span_seconds = (history[-1][1] - history[0][1]).total_seconds()
        if span_seconds >= config.no_movement_duration_seconds:
            distinct_prices = {p for p, _ in history}
            if len(distinct_prices) == 1:
                return FilterResult(
                    passed=False,
                    reason=f"No price movement for {span_seconds:.0f}s (>= {config.no_movement_duration_seconds:.0f}s)",
                )

        return FilterResult(passed=True)
