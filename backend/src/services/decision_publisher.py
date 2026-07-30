"""
services/decision_publisher.py

DecisionPublisher — decides which events one evaluate() call warrants,
mirroring ContextPublisher's (Step 10.7) stateless "diff and build
events" shape. Stays a pure function of (request, result, cache state)
rather than holding any state itself — DecisionCache is passed in and
only ever read here, never mutated (the caller, DecisionEngine, records
the new decision into the cache separately and in a specific order — see
that class for why "read previous status" must happen before "record new
status").

DECISION_CREATED fires on every call — a decision was made, full stop.
DECISION_APPROVED/DECISION_REJECTED are the two outcome-specific events
the spec lists (WAIT and HOLD get none of their own — nothing in the
spec's Events list names DecisionWaiting/DecisionHold). DECISION_UPDATED
fires when this symbol's status differs from its immediately-previous
decision. DECISION_EXPIRED fires once per symbol whose cooldown/pending
hold just aged out of DecisionCache (see that class's prune_expired()).
"""

from src.domain.entities.decision import DecisionRequest, DecisionStatus
from src.domain.entities.decision_event import DecisionEvent, DecisionEventType
from src.domain.entities.decision_result import DecisionResult
from src.services.decision_cache import DecisionCache


class DecisionPublisher:
    def build_events(
        self,
        request: DecisionRequest,
        result: DecisionResult,
        cache: DecisionCache,
        expired_symbols: list[str],
    ) -> list[DecisionEvent]:
        events = [
            DecisionEvent(
                DecisionEventType.DECISION_CREATED, {"symbol": request.symbol, "status": result.status.value}
            )
        ]

        if result.status == DecisionStatus.APPROVED:
            events.append(
                DecisionEvent(
                    DecisionEventType.DECISION_APPROVED,
                    {"symbol": request.symbol, "confidence_score": result.confidence_score},
                )
            )
        elif result.status == DecisionStatus.REJECTED:
            events.append(
                DecisionEvent(
                    DecisionEventType.DECISION_REJECTED,
                    {"symbol": request.symbol, "reasons": result.decision_reasons},
                )
            )

        previous_status = cache.get_last_status(request.symbol)
        if previous_status is not None and previous_status != result.status:
            events.append(
                DecisionEvent(
                    DecisionEventType.DECISION_UPDATED,
                    {"symbol": request.symbol, "previous": previous_status.value, "current": result.status.value},
                )
            )

        for symbol in expired_symbols:
            events.append(DecisionEvent(DecisionEventType.DECISION_EXPIRED, {"symbol": symbol}))

        return events
