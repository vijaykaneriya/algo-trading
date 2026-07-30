"""
services/decision_engine.py

DecisionEngine — the top-level orchestrator: validates the incoming
request, short-circuits HOLD signals, gathers read-only state from three
frozen engines (Market Scanner via CandidateSource, Market Context
Engine via MarketContextProvider, the active broker via IBroker), runs
DecisionPipeline, scores confidence, and publishes the result. This
class does ONLY decision-making — nothing here imports RiskManager,
TradingEngine, or a broker's mutating methods (place_order/close_position/
update_market_price are never called; only the four read-only
get_wallet/get_open_positions/get_orders methods are used, and get_trades
isn't even needed). It never places an order, sizes a position, or
computes a stop-loss/target — those remain entirely the Risk Management
Engine and Trading Engine's job, downstream of whatever a future
orchestrator does with an APPROVED DecisionResult.

Deliberately request-driven, no background Monitor: unlike
InstrumentSelectionEngine/ScannerEngine/MarketContextEngine, this step's
spec Architecture list names no "DecisionMonitor," and a decision only
needs making when an actual new strategy signal arrives — there is no
useful "poll on a timer" cadence for this engine the way there is for a
watchlist or a market regime. POST /decision/evaluate is the only
trigger.

Two independent safety-net downgrades happen here, not inside any single
DecisionRule, because both depend on state spanning the WHOLE decision
(not any one rule's narrow concern):
  - max_pending_decisions: if the pipeline's outcome is WAIT but the
    cache is already at its pending cap, downgrade to REJECTED.
  - min_confidence_score: if the pipeline would otherwise APPROVE but
    confidence is below the configured minimum, downgrade to WAIT (and
    re-check the pending cap on that new WAIT, in case it just tipped
    the cache over the cap too).
"""

from collections.abc import Callable
from datetime import datetime

from loguru import logger

from src.domain.entities.candidate_instrument import CandidateInstrument
from src.domain.entities.decision import DecisionRequest, DecisionStatus
from src.domain.entities.decision_event import DecisionEvent
from src.domain.entities.decision_result import DecisionResult
from src.domain.entities.position import Position
from src.domain.entities.signal import SignalType
from src.domain.interfaces.broker import IBroker
from src.domain.interfaces.candidate_source import CandidateSource
from src.domain.interfaces.market_context_provider import MarketContextProvider
from src.services.confidence_scorer import ConfidenceScorer
from src.services.decision_cache import DecisionCache
from src.services.decision_configuration import DecisionConfiguration
from src.services.decision_context import DecisionContext
from src.services.decision_pipeline import DecisionPipeline, PipelineOutcome
from src.services.decision_publisher import DecisionPublisher
from src.services.decision_validator import DecisionValidator

DecisionEventCallback = Callable[[DecisionEvent], None]


class DecisionEngine:
    def __init__(
        self,
        candidate_source: CandidateSource,
        context_provider: MarketContextProvider,
        broker: IBroker,
        validator: DecisionValidator,
        pipeline: DecisionPipeline,
        scorer: ConfidenceScorer,
        cache: DecisionCache,
        publisher: DecisionPublisher,
        config: DecisionConfiguration,
    ) -> None:
        self._candidate_source = candidate_source
        self._context_provider = context_provider
        self._broker = broker
        self._validator = validator
        self._pipeline = pipeline
        self._scorer = scorer
        self._cache = cache
        self._publisher = publisher
        self._config = config
        self._event_callbacks: list[DecisionEventCallback] = []

    def on_event(self, callback: DecisionEventCallback) -> None:
        self._event_callbacks.append(callback)

    def get_current(self) -> DecisionResult | None:
        return self._cache.get_current()

    def get_history(self, limit: int | None = None) -> list[DecisionResult]:
        return self._cache.get_history(limit)

    async def evaluate(self, request: DecisionRequest) -> DecisionResult:
        now = request.requested_at
        expired_symbols = self._cache.prune_expired(now)

        validation = self._validator.validate(request)
        if not validation.passed:
            result = self._build_result(request, DecisionStatus.REJECTED, [validation.reason or "Invalid request"])
            self._finish(request, result, expired_symbols)
            return result

        if request.signal_type == SignalType.HOLD:
            result = self._build_result(request, DecisionStatus.HOLD, ["Strategy signal is HOLD"])
            self._finish(request, result, expired_symbols)
            return result

        candidate = request.resolved_candidate if request.resolved_candidate is not None else self._find_candidate(request.symbol)
        market_context = self._context_provider.get_current()
        current_position = await self._find_position(request.symbol)
        open_orders = await self._broker.get_orders()
        wallet = await self._broker.get_wallet()

        context = DecisionContext(
            candidate=candidate, market_context=market_context, current_position=current_position,
            open_orders=open_orders, wallet=wallet, now=now, config=self._config,
        )

        outcome = self._pipeline.run(request, context)
        outcome = self._apply_pending_cap(outcome, now)

        confidence = self._scorer.score(request, context)
        if outcome.status == DecisionStatus.APPROVED and confidence < self._config.min_confidence_score:
            outcome = PipelineOutcome(
                status=DecisionStatus.WAIT,
                reasons=[f"Confidence {confidence:.2f} below minimum {self._config.min_confidence_score:.2f}"],
            )
            outcome = self._apply_pending_cap(outcome, now)

        context_score = market_context.score.value if market_context is not None else None
        scanner_score = candidate.scanner_score if candidate is not None else None

        result = self._build_result(
            request, outcome.status, outcome.reasons, context_score, scanner_score, confidence, candidate
        )
        self._finish(request, result, expired_symbols)
        return result

    def _apply_pending_cap(self, outcome: PipelineOutcome, now: datetime) -> PipelineOutcome:
        if outcome.status != DecisionStatus.WAIT:
            return outcome
        if self._cache.pending_count(now) < self._config.max_pending_decisions:
            return outcome
        return PipelineOutcome(status=DecisionStatus.REJECTED, reasons=[*outcome.reasons, "Maximum pending decisions reached"])

    def _finish(self, request: DecisionRequest, result: DecisionResult, expired_symbols: list[str]) -> None:
        events = self._publisher.build_events(request, result, self._cache, expired_symbols)
        self._cache.record_decision(request, result, self._config.cooldown_seconds)
        for event in events:
            self._emit(event)
        logger.info(
            f"DecisionEngine: evaluated | symbol={request.symbol} strategy={request.strategy_name} "
            f"status={result.status.value} confidence={result.confidence_score:.2f} reasons={result.decision_reasons}"
        )

    def _build_result(
        self,
        request: DecisionRequest,
        status: DecisionStatus,
        reasons: list[str],
        context_score: float | None = None,
        scanner_score: float | None = None,
        confidence: float = 0.0,
        candidate: CandidateInstrument | None = None,
    ) -> DecisionResult:
        return DecisionResult(
            status=status,
            instrument=request.symbol,
            underlying=request.underlying,
            expiry=candidate.expiry if candidate is not None else None,
            strike=candidate.strike if candidate is not None else None,
            option_type=candidate.option_type if candidate is not None else None,
            signal_direction=request.signal_type,
            strategy_name=request.strategy_name,
            decision_timestamp=request.requested_at,
            decision_reasons=reasons,
            context_score=context_score,
            scanner_score=scanner_score,
            confidence_score=confidence,
            reference_price=candidate.ltp if candidate is not None else None,
            security_id=candidate.security_id if candidate is not None else None,
            exchange_segment=candidate.exchange_segment if candidate is not None else None,
        )

    def _find_candidate(self, symbol: str) -> CandidateInstrument | None:
        for candidate in self._candidate_source.get_candidates():
            if candidate.trading_symbol == symbol:
                return candidate
        for candidate in self._candidate_source.get_rejected():
            if candidate.trading_symbol == symbol:
                return candidate
        return None

    async def _find_position(self, symbol: str) -> Position | None:
        for position in await self._broker.get_open_positions():
            if position.symbol == symbol:
                return position
        return None

    def _emit(self, event: DecisionEvent) -> None:
        logger.debug(f"DecisionEngine: event {event.event_type.value} | {event.payload}")
        for callback in self._event_callbacks:
            try:
                callback(event)
            except Exception as exc:
                logger.error(f"DecisionEngine: on_event callback error: {exc}")
