"""
services/instrument_cache.py

InstrumentCache — a plain TTL cache in front of DhanInstrumentProvider.
Exists specifically because the Option Chain API is rate-limited to one
unique request every 3 seconds (Dhan-enforced) — with a 5-second spot
refresh and 30-second watchlist refresh both wanting option-chain data,
an uncached OptionChainManager would exceed that limit almost
immediately. Two independent TTLs because expiry lists change roughly
weekly while option chains (OI/LTP/Greeks) are meaningfully stale within
seconds — collapsing them into one TTL would force a bad compromise on
one or the other.
"""

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Generic, TypeVar

T = TypeVar("T")


@dataclass
class _CacheEntry(Generic[T]):
    value: T
    expires_at: datetime


class InstrumentCache:
    """Two independent TTL caches: expiry lists (keyed by underlying) and option chains (keyed by underlying+expiry)."""

    def __init__(self, expiry_ttl_seconds: float, option_chain_ttl_seconds: float) -> None:
        self._expiry_ttl = expiry_ttl_seconds
        self._option_chain_ttl = option_chain_ttl_seconds
        self._expiry_cache: dict[str, _CacheEntry[list[date]]] = {}
        self._option_chain_cache: dict[str, _CacheEntry[dict]] = {}

    def get_expiry_list(self, underlying: str) -> list[date] | None:
        return self._get(self._expiry_cache, underlying)

    def set_expiry_list(self, underlying: str, expiries: list[date]) -> None:
        self._set(self._expiry_cache, underlying, expiries, self._expiry_ttl)

    def get_option_chain(self, underlying: str, expiry: date) -> dict | None:
        return self._get(self._option_chain_cache, f"{underlying}:{expiry.isoformat()}")

    def set_option_chain(self, underlying: str, expiry: date, chain: dict) -> None:
        self._set(self._option_chain_cache, f"{underlying}:{expiry.isoformat()}", chain, self._option_chain_ttl)

    def invalidate_all(self) -> None:
        self._expiry_cache.clear()
        self._option_chain_cache.clear()

    def stats(self) -> dict:
        now = datetime.now(timezone.utc)
        return {
            "expiry_entries": len(self._expiry_cache),
            "option_chain_entries": len(self._option_chain_cache),
            "expiry_fresh": sum(1 for e in self._expiry_cache.values() if e.expires_at > now),
            "option_chain_fresh": sum(1 for e in self._option_chain_cache.values() if e.expires_at > now),
        }

    @staticmethod
    def _get(store: dict[str, "_CacheEntry[T]"], key: str) -> T | None:
        entry = store.get(key)
        if entry is None:
            return None
        if entry.expires_at <= datetime.now(timezone.utc):
            del store[key]  # stale entries are evicted lazily, on next access
            return None
        return entry.value

    @staticmethod
    def _set(store: dict[str, "_CacheEntry[T]"], key: str, value: T, ttl_seconds: float) -> None:
        store[key] = _CacheEntry(value=value, expires_at=datetime.now(timezone.utc) + timedelta(seconds=ttl_seconds))
