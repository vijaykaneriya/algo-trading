"""
services/decision_cache.py

DecisionCache — storage + duplicate/cooldown bookkeeping for the
Decision Engine: the current (most recent, global) decision, a bounded
history ring buffer for GET /decision/history (mirrors ContextCache),
and per-symbol state that DuplicateSignalRule and DecisionEngine need:

  - Exact-signal dedup: has this (symbol, strategy, signal_timestamp)
    already been decided within duplicate_window_seconds? Recorded for
    EVERY decision regardless of outcome — resubmitting the identical
    historical signal is never valid to reprocess, whatever it was
    decided last time.

  - Active holds: one entry per symbol, either an APPROVED cooldown (new
    decisions for that symbol blocked until it expires) or a WAIT hold
    (counts toward max_pending_decisions until it expires). Unified into
    one dict because a symbol can only be in one of these states at a
    time — an approved symbol isn't simultaneously "pending." Only
    APPROVED/WAIT outcomes write a hold; a REJECTED or HOLD decision for
    a symbol leaves any existing hold untouched (see record_decision) —
    otherwise a duplicate resubmission that gets REJECTED would silently
    wipe out the cooldown its own original APPROVAL just established.

Both maps are pruned lazily, on access — same pattern as
InstrumentCache/ScannerCache (Steps 10.5/10.6): no background sweep,
just "is this entry still fresh when I look at it." prune_expired()
returns what just aged out so DecisionEngine can emit DECISION_EXPIRED
for it — this cache never emits events itself, staying pure storage.
"""

from collections import deque
from dataclasses import dataclass
from datetime import datetime, timedelta

from src.domain.entities.decision import DecisionRequest, DecisionStatus
from src.domain.entities.decision_result import DecisionResult


@dataclass
class _ActiveHold:
    status: DecisionStatus  # APPROVED (cooldown) or WAIT (pending)
    expires_at: datetime


class DecisionCache:
    def __init__(self, ttl_seconds: float, history_max_size: int) -> None:
        self._ttl_seconds = ttl_seconds
        self._current: DecisionResult | None = None
        self._history: deque[DecisionResult] = deque(maxlen=history_max_size)

        self._seen_signals: dict[tuple[str, str, datetime], datetime] = {}  # key -> expires_at
        self._active_holds: dict[str, _ActiveHold] = {}
        self._last_status: dict[str, DecisionStatus] = {}

    # ── Current / history ────────────────────────────────────────

    def get_current(self) -> DecisionResult | None:
        return self._current

    def get_history(self, limit: int | None = None) -> list[DecisionResult]:
        history = list(self._history)
        return history[-limit:] if limit is not None else history

    def get_last_status(self, symbol: str) -> DecisionStatus | None:
        return self._last_status.get(symbol)

    # ── Recording ────────────────────────────────────────────────

    def record_decision(
        self, request: DecisionRequest, result: DecisionResult, cooldown_seconds: float
    ) -> None:
        self._current = result
        self._history.append(result)
        self._last_status[request.symbol] = result.status

        signal_key = (request.symbol, request.strategy_name, request.signal_timestamp)
        self._seen_signals[signal_key] = request.requested_at + timedelta(seconds=self._ttl_seconds)

        if result.status == DecisionStatus.APPROVED:
            self._active_holds[request.symbol] = _ActiveHold(
                status=DecisionStatus.APPROVED, expires_at=request.requested_at + timedelta(seconds=cooldown_seconds)
            )
        elif result.status == DecisionStatus.WAIT:
            self._active_holds[request.symbol] = _ActiveHold(
                status=DecisionStatus.WAIT, expires_at=request.requested_at + timedelta(seconds=self._ttl_seconds)
            )
        # REJECTED and HOLD deliberately leave _active_holds untouched: a REJECTED
        # duplicate resubmission (or an unrelated rejection) must never clear an
        # existing APPROVED cooldown or WAIT pending-hold for the same symbol —
        # only a NEW APPROVED/WAIT decision supersedes one, or it expires on its
        # own via prune_expired().

    # ── Duplicate / cooldown queries ─────────────────────────────

    def is_duplicate_signal(self, request: DecisionRequest) -> bool:
        signal_key = (request.symbol, request.strategy_name, request.signal_timestamp)
        expires_at = self._seen_signals.get(signal_key)
        return expires_at is not None and expires_at > request.requested_at

    def get_cooldown_remaining_seconds(self, symbol: str, now: datetime) -> float:
        hold = self._active_holds.get(symbol)
        if hold is None or hold.status != DecisionStatus.APPROVED:
            return 0.0
        remaining = (hold.expires_at - now).total_seconds()
        return max(0.0, remaining)

    def pending_count(self, now: datetime) -> int:
        return sum(1 for h in self._active_holds.values() if h.status == DecisionStatus.WAIT and h.expires_at > now)

    # ── Maintenance ──────────────────────────────────────────────

    def prune_expired(self, now: datetime) -> list[str]:
        """Evicts stale entries; returns the symbols whose active hold just expired."""
        for key, expires_at in list(self._seen_signals.items()):
            if expires_at <= now:
                del self._seen_signals[key]

        expired_symbols = [symbol for symbol, hold in self._active_holds.items() if hold.expires_at <= now]
        for symbol in expired_symbols:
            del self._active_holds[symbol]
        return expired_symbols

    def stats(self) -> dict:
        return {
            "has_current": self._current is not None,
            "history_size": len(self._history),
            "active_holds": len(self._active_holds),
            "seen_signals": len(self._seen_signals),
        }
