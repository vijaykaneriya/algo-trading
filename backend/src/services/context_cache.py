"""
services/context_cache.py

ContextCache — storage only (matches InstrumentCache/ScannerCache's
scope from Steps 10.5/10.6): the current snapshot, a bounded history
ring buffer for GET /context/history, and a TTL used purely to report
staleness (is_current_stale) — NOT to gate recomputation. Recomputing a
ContextSnapshot is cheap, pure math over already-fetched candles, so
there is no reason to block a refresh() call the way InstrumentCache
blocks a rate-limited Dhan call. Deciding WHETHER a new snapshot is
"meaningfully different" enough to publish is ContextPublisher's job,
not this class's — this one just remembers what the latest snapshot
was and how long ago it landed.
"""

from collections import deque
from datetime import datetime, timedelta, timezone

from src.domain.entities.context_snapshot import ContextSnapshot


class ContextCache:
    def __init__(self, snapshot_ttl_seconds: float, history_max_size: int) -> None:
        self._ttl = snapshot_ttl_seconds
        self._current: ContextSnapshot | None = None
        self._set_at: datetime | None = None
        self._history: deque[ContextSnapshot] = deque(maxlen=history_max_size)

    def get_current(self) -> ContextSnapshot | None:
        return self._current

    def set_current(self, snapshot: ContextSnapshot) -> None:
        self._current = snapshot
        self._set_at = datetime.now(timezone.utc)
        self._history.append(snapshot)

    def get_history(self, limit: int | None = None) -> list[ContextSnapshot]:
        history = list(self._history)
        if limit is not None:
            return history[-limit:]
        return history

    def is_current_stale(self) -> bool:
        if self._set_at is None:
            return True
        return datetime.now(timezone.utc) - self._set_at > timedelta(seconds=self._ttl)

    def invalidate(self) -> None:
        self._current = None
        self._set_at = None
        self._history.clear()

    def stats(self) -> dict:
        return {
            "has_current": self._current is not None,
            "history_size": len(self._history),
            "is_stale": self.is_current_stale(),
        }
