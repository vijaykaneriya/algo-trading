"""
domain/entities/scanner_result.py

ScannerResult — the output of one ScannerEngine.run(): the ranked
candidate list, everything that was rejected (with reasons, via
CandidateInstrument.rejected_filters), and how many instruments the
watchlist actually contained at scan time. Mirrors WatchlistSnapshot's
role in Step 10.5 — one immutable value returned by the top-level
orchestrator's main method.
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone

from src.domain.entities.candidate_instrument import CandidateInstrument


@dataclass(frozen=True, slots=True)
class ScannerResult:
    candidates: list[CandidateInstrument]   # accepted, ranked highest scanner_score first, capped at max_candidates
    rejected: list[CandidateInstrument] = field(default_factory=list)
    reason: str = ""
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    total_scanned: int = 0
