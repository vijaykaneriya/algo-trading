"""
services/scanner_engine.py

ScannerEngine — the top-level orchestrator implementing MarketScanner.
Wires WatchlistSource (read-only view onto the Instrument Selection
Engine — see domain/interfaces/watchlist_source.py) + ScannerMarketDataAdapter
+ ScannerPipeline + CandidateScorer into the full flow the spec
describes:

    Watchlist -> Market Data Validation -> Premium -> Volume ->
    Liquidity -> Spread -> Price Movement -> Fresh Data -> Candidate List
    -> Scoring -> Ranking -> Top N

This class does ONLY scanning/filtering/ranking — nothing here imports
SignalEngine, RiskManager, TradingEngine, or any broker, and nothing
here computes EMA/RSI/VWAP or decides BUY/SELL. A future Strategy Engine
consumes this purely through the MarketScanner interface (get_candidates
/ on_event), never learning which filter rejected what or how a score
was weighted — see the interface's own docstring for how that's enforced
structurally, not just by convention.
"""

import time
from collections.abc import Callable
from datetime import datetime, timezone

from loguru import logger

from src.domain.entities.candidate_instrument import CandidateInstrument, ValidationStatus
from src.domain.entities.scanner_event import ScannerEvent, ScannerEventType
from src.domain.entities.scanner_result import ScannerResult
from src.domain.entities.scanner_statistics import ScannerStatistics
from src.domain.interfaces.market_scanner import MarketScanner
from src.domain.interfaces.watchlist_source import WatchlistSource
from src.domain.entities.instrument_metadata import InstrumentMetadata
from src.services.candidate_scorer import CandidateScorer
from src.services.scanner_cache import ScannerCache
from src.services.scanner_configuration import ScannerConfiguration
from src.services.scanner_context import ScannerContext
from src.services.scanner_market_data_adapter import ScannerMarketDataAdapter
from src.services.scanner_pipeline import ScannerPipeline

ScannerEventCallback = Callable[[ScannerEvent], None]


class ScannerEngine(MarketScanner):
    def __init__(
        self,
        watchlist_source: WatchlistSource,
        market_data_adapter: ScannerMarketDataAdapter,
        pipeline: ScannerPipeline,
        scorer: CandidateScorer,
        cache: ScannerCache,
        config: ScannerConfiguration,
    ) -> None:
        self._watchlist_source = watchlist_source
        self._market_data_adapter = market_data_adapter
        self._pipeline = pipeline
        self._scorer = scorer
        self._cache = cache
        self._config = config

        self._candidates: list[CandidateInstrument] = []
        self._rejected: list[CandidateInstrument] = []
        self._event_callbacks: list[ScannerEventCallback] = []
        self._previous_ranked_keys: set[str] = set()

        self._total_runs = 0
        self._last_run_at: datetime | None = None
        self._last_run_reason: str | None = None
        self._last_duration_ms = 0.0
        self._total_scanned = 0
        self._total_accepted = 0
        self._total_rejected = 0
        self._rejected_by_filter: dict[str, int] = {}

    def on_event(self, callback: ScannerEventCallback) -> None:
        self._event_callbacks.append(callback)

    def get_candidates(self) -> list[CandidateInstrument]:
        return list(self._candidates)

    def get_rejected(self) -> list[CandidateInstrument]:
        return list(self._rejected)

    def get_statistics(self) -> ScannerStatistics:
        return ScannerStatistics(
            total_runs=self._total_runs,
            last_run_at=self._last_run_at,
            last_run_reason=self._last_run_reason,
            last_duration_ms=self._last_duration_ms,
            total_scanned=self._total_scanned,
            total_accepted=self._total_accepted,
            total_rejected=self._total_rejected,
            rejected_by_filter=dict(self._rejected_by_filter),
        )

    async def run(self, reason: str = "scheduled") -> ScannerResult:
        start = time.perf_counter()
        now = datetime.now(timezone.utc)

        watchlist = self._watchlist_source.get_watchlist()
        await self._market_data_adapter.ensure_subscribed(watchlist)
        self._emit(ScannerEventType.WATCHLIST_PROCESSED, {"count": len(watchlist)})

        context = ScannerContext(
            config=self._config, cache=self._cache, current_atm=self._watchlist_source.get_current_atm(), now=now
        )

        accepted: list[CandidateInstrument] = []
        rejected: list[CandidateInstrument] = []
        for instrument in watchlist:
            candidate = self._build_candidate(instrument, now)
            candidate = self._pipeline.run(candidate, context)
            if candidate.validation_status == ValidationStatus.ACCEPTED:
                candidate.scanner_score = self._scorer.score(candidate, context)
                accepted.append(candidate)
                self._emit(
                    ScannerEventType.CANDIDATE_ACCEPTED,
                    {"trading_symbol": candidate.trading_symbol, "score": candidate.scanner_score},
                )
            else:
                rejected.append(candidate)
                failed_filter = candidate.rejected_filters[-1] if candidate.rejected_filters else "unknown"
                self._rejected_by_filter[failed_filter] = self._rejected_by_filter.get(failed_filter, 0) + 1
                self._emit(
                    ScannerEventType.CANDIDATE_REJECTED,
                    {"trading_symbol": candidate.trading_symbol, "filter": failed_filter},
                )

        accepted.sort(key=lambda c: c.scanner_score, reverse=True)
        ranked = accepted[: self._config.max_candidates]

        ranked_keys = {c.key for c in ranked}
        if ranked_keys != self._previous_ranked_keys:
            self._emit(ScannerEventType.SCANNER_UPDATED, {"count": len(ranked)})
        self._previous_ranked_keys = ranked_keys

        self._candidates = ranked
        self._rejected = rejected

        duration_ms = (time.perf_counter() - start) * 1000
        self._total_runs += 1
        self._last_run_at = now
        self._last_run_reason = reason
        self._last_duration_ms = duration_ms
        self._total_scanned += len(watchlist)
        self._total_accepted += len(ranked)
        self._total_rejected += len(rejected)

        self._emit(
            ScannerEventType.SCANNER_COMPLETED,
            {
                "reason": reason, "total": len(watchlist), "accepted": len(ranked),
                "rejected": len(rejected), "duration_ms": round(duration_ms, 2),
            },
        )

        logger.info(
            f"ScannerEngine: run complete | reason={reason} scanned={len(watchlist)} "
            f"accepted={len(ranked)} rejected={len(rejected)} duration_ms={duration_ms:.1f}"
        )

        return ScannerResult(candidates=ranked, rejected=rejected, reason=reason, timestamp=now, total_scanned=len(watchlist))

    def _build_candidate(self, instrument: InstrumentMetadata, now: datetime) -> CandidateInstrument:
        snapshot = self._market_data_adapter.get_snapshot(instrument.security_id)
        if snapshot is not None:
            ltp, volume = snapshot.ltp, snapshot.volume
            bid, ask = snapshot.bid, snapshot.ask
            bid_qty, ask_qty, oi = snapshot.bid_qty, snapshot.ask_qty, snapshot.oi
            timestamp = snapshot.timestamp
        else:
            # No live tick yet -- honest fallback to the Instrument Selection
            # Engine's own option-chain-sourced LTP. Volume/bid/ask are left
            # None rather than fabricated (see ScannerMarketDataAdapter docstring).
            ltp, volume, bid, ask, bid_qty, ask_qty, oi = instrument.last_price, None, None, None, None, None, None
            timestamp = instrument.last_updated

        return CandidateInstrument(
            trading_symbol=instrument.trading_symbol,
            security_id=instrument.security_id,
            strike=instrument.strike,
            option_type=instrument.option_type,
            expiry=instrument.expiry,
            status=instrument.status,
            ltp=ltp, volume=volume, bid=bid, ask=ask, bid_qty=bid_qty, ask_qty=ask_qty, oi=oi,
            timestamp=timestamp or now,
            exchange_segment=instrument.exchange,
        )

    def _emit(self, event_type: ScannerEventType, payload: dict) -> None:
        event = ScannerEvent(event_type=event_type, payload=payload)
        logger.debug(f"ScannerEngine: event {event_type.value} | {payload}")
        for callback in self._event_callbacks:
            try:
                callback(event)
            except Exception as exc:
                logger.error(f"ScannerEngine: on_event callback error: {exc}")
