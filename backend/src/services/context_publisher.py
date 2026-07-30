"""
services/context_publisher.py

ContextPublisher — decides WHICH events a new ContextSnapshot warrants,
compared to the previous one. Kept separate from MarketContextEngine
(the orchestrator) and ContextCache (storage) for the same single-
responsibility reason ScannerEngine's event logic is inline but
InstrumentSelectionEngine's diffing is delegated to WatchlistManager —
here the diffing rule is non-trivial enough (six independently-tracked
fields, one general event plus five specific ones) to deserve its own
class, matching the spec's explicit "ContextPublisher" component.

"Publish updates only when the context changes meaningfully" (spec,
Cache section) is implemented here: CONTEXT_UPDATED only fires when at
least one tracked field actually differs (or on the very first snapshot
ever) — an unchanged re-analysis emits nothing, deliberately, so
listeners never see redundant noise.

Momentum and MarketHealth changes contribute to "did anything change"
(so CONTEXT_UPDATED fires) even though the spec names no dedicated
MomentumChanged/HealthChanged event — only the five explicitly listed
event types exist; everything else that changes just piggybacks on the
general CONTEXT_UPDATED event's payload.
"""

from src.domain.entities.context_event import ContextEvent, ContextEventType
from src.domain.entities.context_snapshot import ContextSnapshot


class ContextPublisher:
    def diff_and_build_events(
        self, new: ContextSnapshot, previous: ContextSnapshot | None
    ) -> list[ContextEvent]:
        if previous is None:
            return [
                ContextEvent(
                    ContextEventType.CONTEXT_UPDATED,
                    {"reason": "initial", "score": new.score.value, "status": new.status.value},
                )
            ]

        events: list[ContextEvent] = []
        changed = False

        if new.trend != previous.trend:
            events.append(
                ContextEvent(ContextEventType.TREND_CHANGED, {"previous": previous.trend.value, "current": new.trend.value})
            )
            changed = True
        if new.volatility != previous.volatility:
            events.append(
                ContextEvent(
                    ContextEventType.VOLATILITY_CHANGED,
                    {"previous": previous.volatility.value, "current": new.volatility.value},
                )
            )
            changed = True
        if new.session != previous.session:
            events.append(
                ContextEvent(ContextEventType.SESSION_CHANGED, {"previous": previous.session.value, "current": new.session.value})
            )
            changed = True
        if new.trading_window != previous.trading_window:
            events.append(
                ContextEvent(
                    ContextEventType.TRADING_WINDOW_CHANGED,
                    {"previous": previous.trading_window.value, "current": new.trading_window.value},
                )
            )
            changed = True
        if new.expiry_context.expiry_type != previous.expiry_context.expiry_type:
            events.append(
                ContextEvent(
                    ContextEventType.EXPIRY_CHANGED,
                    {
                        "previous": previous.expiry_context.expiry_type.value,
                        "current": new.expiry_context.expiry_type.value,
                    },
                )
            )
            changed = True

        if not changed:
            changed = new.momentum != previous.momentum or new.market_health != previous.market_health

        if changed:
            events.append(
                ContextEvent(ContextEventType.CONTEXT_UPDATED, {"score": new.score.value, "status": new.status.value})
            )

        return events
