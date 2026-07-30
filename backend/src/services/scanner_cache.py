"""
services/scanner_cache.py

ScannerCache — two independent responsibilities, same "why two caches"
reasoning as InstrumentCache (Step 10.5):

  1. Score cache: avoids recomputing CandidateScorer.score() for a
     candidate whose market data hasn't actually changed since the last
     run. Keyed by candidate key + a cheap fingerprint of the fields the
     score actually depends on (ltp, volume, bid, ask, liquidity_score) —
     if the fingerprint matches the cached one AND the entry hasn't
     expired, the cached score is reused; any change to those fields
     invalidates it immediately, TTL or not. This is what "Automatically
     invalidate stale cache" means here: correctness (fingerprint) comes
     first, TTL is just a backstop for candidates whose data has gone
     silent (e.g. a name that drops out of live ticks entirely).

  2. Price history: a short, bounded rolling buffer of (price, timestamp)
     per candidate, purely so PriceMovementFilter can detect "no movement
     for configured duration" and "price spikes" — comparisons that are
     impossible from a single snapshot. Capped at a fixed length so
     memory use never grows with uptime, independent of TTL.
"""

from collections import deque
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Generic, TypeVar

T = TypeVar("T")

_PRICE_HISTORY_MAXLEN = 20


@dataclass
class _CacheEntry(Generic[T]):
    value: T
    fingerprint: tuple
    expires_at: datetime


class ScannerCache:
    def __init__(self, score_ttl_seconds: float) -> None:
        self._score_ttl = score_ttl_seconds
        self._score_cache: dict[str, _CacheEntry[float]] = {}
        self._price_history: dict[str, deque[tuple[float, datetime]]] = {}

    # ── Score cache ─────────────────────────────────────────────

    def get_score(self, key: str, fingerprint: tuple) -> float | None:
        entry = self._score_cache.get(key)
        if entry is None:
            return None
        if entry.fingerprint != fingerprint:
            del self._score_cache[key]  # data changed -- stale regardless of TTL
            return None
        if entry.expires_at <= datetime.now(timezone.utc):
            del self._score_cache[key]
            return None
        return entry.value

    def set_score(self, key: str, fingerprint: tuple, score: float) -> None:
        self._score_cache[key] = _CacheEntry(
            value=score,
            fingerprint=fingerprint,
            expires_at=datetime.now(timezone.utc) + timedelta(seconds=self._score_ttl),
        )

    # ── Price history (for PriceMovementFilter) ────────────────

    def record_price(self, key: str, price: float, timestamp: datetime) -> None:
        history = self._price_history.setdefault(key, deque(maxlen=_PRICE_HISTORY_MAXLEN))
        history.append((price, timestamp))

    def get_price_history(self, key: str) -> list[tuple[float, datetime]]:
        return list(self._price_history.get(key, ()))

    # ── Maintenance ──────────────────────────────────────────────

    def invalidate_all(self) -> None:
        self._score_cache.clear()
        self._price_history.clear()

    def stats(self) -> dict:
        now = datetime.now(timezone.utc)
        return {
            "score_entries": len(self._score_cache),
            "score_fresh": sum(1 for e in self._score_cache.values() if e.expires_at > now),
            "price_history_entries": len(self._price_history),
        }
