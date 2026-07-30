"""
domain/entities/watchlist.py

WatchlistSnapshot — the output of one WatchlistManager update: the
current set of instruments plus a diff against whatever the previous
watchlist was, and why it changed. This diff (added/removed/updated) is
what SubscriptionManager acts on and what WatchlistUpdated events carry.
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone

from src.domain.entities.instrument_metadata import InstrumentMetadata


@dataclass(frozen=True, slots=True)
class WatchlistSnapshot:
    instruments: list[InstrumentMetadata]
    added: list[InstrumentMetadata] = field(default_factory=list)
    removed: list[InstrumentMetadata] = field(default_factory=list)
    updated: list[InstrumentMetadata] = field(default_factory=list)
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    reason: str = ""
