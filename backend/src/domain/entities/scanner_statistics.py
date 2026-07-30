"""
domain/entities/scanner_statistics.py

ScannerStatistics — an immutable snapshot of the scanner's aggregate
counters, at the moment get_statistics() was called. Deliberately just
data (no methods) so it belongs in the domain layer and MarketScanner's
interface can return it without services/ leaking into domain/ (services
depend on domain, never the other way around — see the note in
domain/interfaces/market_scanner.py). The mutable counters themselves
live in ScannerEngine (services/scanner_engine.py), which builds a fresh
instance of this class on every get_statistics() call.
"""

from dataclasses import dataclass, field
from datetime import datetime


@dataclass(frozen=True, slots=True)
class ScannerStatistics:
    total_runs: int = 0
    last_run_at: datetime | None = None
    last_run_reason: str | None = None
    last_duration_ms: float = 0.0
    total_scanned: int = 0
    total_accepted: int = 0
    total_rejected: int = 0
    rejected_by_filter: dict[str, int] = field(default_factory=dict)
