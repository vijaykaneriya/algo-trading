"""
domain/interfaces/candidate_source.py

CandidateSource — the Decision Engine's only dependency on the Market
Scanner (Step 10.6). A typing.Protocol, not an ABC, for the same reason
as WatchlistSource/ExpirySource: ScannerEngine is frozen and declares no
interface inheritance beyond implementing the (also structural-friendly)
MarketScanner ABC — depending on that whole ABC here would pull in
run()/get_statistics()/on_event(), none of which DecisionRule
implementations need (Interface Segregation). This narrower Protocol is
satisfied structurally by the same ScannerEngine instance with zero
changes to it.

get_candidates() returns only the ranked, capped, currently-accepted
list — get_rejected() is included too so CandidateValidityRule can tell
"this instrument was explicitly rejected by the scanner" (a specific,
attributable reason) apart from "this instrument has never been seen by
the scanner at all" (an honest absence, not a rejection).
"""

from typing import Protocol

from src.domain.entities.candidate_instrument import CandidateInstrument


class CandidateSource(Protocol):
    def get_candidates(self) -> list[CandidateInstrument]: ...

    def get_rejected(self) -> list[CandidateInstrument]: ...
