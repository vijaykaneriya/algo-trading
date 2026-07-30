"""
services/watchlist_manager.py

WatchlistManager — owns the current and previous watchlist and computes
the diff (added/removed/updated) between them on every update(). Keyed
by InstrumentMetadata.key (underlying:expiry:strike:option_type), not
security_id — a strike rolling from one expiry to the next is a
different contract even if Dhan happened to reuse a security_id, and
keying on the business identity is what makes that distinction correct.
"""

from src.domain.entities.instrument_metadata import InstrumentMetadata
from src.domain.entities.watchlist import WatchlistSnapshot


class WatchlistManager:
    def __init__(self) -> None:
        self._current: dict[str, InstrumentMetadata] = {}

    def update(self, new_instruments: list[InstrumentMetadata], reason: str) -> WatchlistSnapshot:
        new_by_key = {i.key: i for i in new_instruments}
        previous_keys = set(self._current.keys())
        new_keys = set(new_by_key.keys())

        added = [new_by_key[k] for k in (new_keys - previous_keys)]
        removed = [self._current[k] for k in (previous_keys - new_keys)]
        updated = [
            new_by_key[k]
            for k in (new_keys & previous_keys)
            if self._current[k].last_price != new_by_key[k].last_price
            or self._current[k].security_id != new_by_key[k].security_id
        ]

        self._current = new_by_key
        return WatchlistSnapshot(
            instruments=list(new_by_key.values()), added=added, removed=removed, updated=updated, reason=reason
        )

    def current(self) -> list[InstrumentMetadata]:
        return list(self._current.values())

    def get(self, key: str) -> InstrumentMetadata | None:
        return self._current.get(key)
