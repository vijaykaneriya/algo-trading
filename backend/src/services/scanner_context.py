"""
services/scanner_context.py

ScannerContext — everything a ScannerFilter or CandidateScorer needs
that isn't on the candidate itself: configuration, the cache (for price
history / score memoization), the current ATM strike (for the "Nearest
ATM" scoring factor), and "now" (captured once per run so every filter
in the same pass agrees on the current time, rather than each calling
datetime.now() independently and risking a boundary inconsistency
between, say, FreshDataFilter and the scorer's freshness factor).

A plain dataclass, not a service with behavior — this is a data holder,
constructed fresh by ScannerEngine at the start of every run() call.
"""

from dataclasses import dataclass
from datetime import datetime

from src.services.scanner_cache import ScannerCache
from src.services.scanner_configuration import ScannerConfiguration


@dataclass(frozen=True, slots=True)
class ScannerContext:
    config: ScannerConfiguration
    cache: ScannerCache
    current_atm: float | None
    now: datetime
