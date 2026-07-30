"""
services/risk_cache.py

RiskCache — the spec's "RiskCache" component: recent decisions (a
bounded history ring buffer, replacing Step 11's unbounded rejection-only
`_violations` list — see RiskManager, which keeps get_violations()
working unchanged by filtering this same history), a cached "portfolio
snapshot" (the RiskContext most recently passed to validate(), with a
TTL used only for staleness reporting — GET /risk/limits reads from
here instead of requiring a fresh broker call), and recent-duplicate
visibility (derived from history by symbol, rather than duplicating
DuplicateSignalRule's own proven internal dedup state — that rule is
untouched by Step 10.9).

Same "storage only, no decision logic" scope as ContextCache/ScannerCache/
DecisionCache (Steps 10.6/10.7/10.8) — pruning is lazy, on access, no
background sweep.
"""

from collections import deque
from datetime import datetime, timedelta, timezone

from src.domain.entities.risk import RiskContext, RiskDecision


class RiskCache:
    def __init__(self, ttl_seconds: float, history_max_size: int) -> None:
        self._ttl_seconds = ttl_seconds
        self._history: deque[RiskDecision] = deque(maxlen=history_max_size)
        self._portfolio_snapshot: RiskContext | None = None
        self._snapshot_at: datetime | None = None

    # ── Decision history ─────────────────────────────────────────

    def record_decision(self, decision: RiskDecision) -> None:
        self._history.append(decision)

    def get_history(self, limit: int | None = None) -> list[RiskDecision]:
        history = list(self._history)
        return history[-limit:] if limit is not None else history

    def get_violations(self) -> list[RiskDecision]:
        return [d for d in self._history if not d.allowed]

    def get_recent_requests_for_symbol(self, symbol: str) -> list[RiskDecision]:
        return [d for d in self._history if d.trade_request is not None and d.trade_request.symbol == symbol]

    # ── Portfolio snapshot ───────────────────────────────────────

    def set_portfolio_snapshot(self, context: RiskContext, now: datetime | None = None) -> None:
        self._portfolio_snapshot = context
        self._snapshot_at = now or datetime.now(timezone.utc)

    def get_portfolio_snapshot(self) -> RiskContext | None:
        return self._portfolio_snapshot

    def get_snapshot_timestamp(self) -> datetime | None:
        return self._snapshot_at

    def is_snapshot_stale(self, now: datetime | None = None) -> bool:
        if self._snapshot_at is None:
            return True
        now = now or datetime.now(timezone.utc)
        return now - self._snapshot_at > timedelta(seconds=self._ttl_seconds)

    # ── Maintenance ──────────────────────────────────────────────

    def invalidate_snapshot(self) -> None:
        self._portfolio_snapshot = None
        self._snapshot_at = None

    def stats(self) -> dict:
        return {
            "history_size": len(self._history),
            "has_portfolio_snapshot": self._portfolio_snapshot is not None,
            "snapshot_stale": self.is_snapshot_stale(),
        }
