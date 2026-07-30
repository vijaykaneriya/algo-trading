"""
services/decision_context.py

DecisionContext — everything a DecisionRule, DecisionValidator, or
ConfidenceScorer needs beyond the DecisionRequest itself. Lives in
services/, not domain/entities/, because it carries a DecisionConfiguration
reference — a services-layer concept — the same reason ScannerContext
(Step 10.6) and not a domain entity either.

candidate/market_context/current_position are Optional because a
request can legitimately arrive when the Market Scanner hasn't produced
a candidate for that symbol yet, the Market Context Engine hasn't run
its first refresh() yet, or the caller simply has no open position for
the symbol — all normal states, not errors. Rules must handle None
explicitly.
"""

from dataclasses import dataclass, field
from datetime import datetime

from src.domain.entities.candidate_instrument import CandidateInstrument
from src.domain.entities.context_snapshot import ContextSnapshot
from src.domain.entities.order import Order
from src.domain.entities.position import Position
from src.domain.entities.wallet import WalletSnapshot
from src.services.decision_configuration import DecisionConfiguration


@dataclass(frozen=True, slots=True)
class DecisionContext:
    candidate: CandidateInstrument | None
    market_context: ContextSnapshot | None
    current_position: Position | None
    open_orders: list[Order]
    wallet: WalletSnapshot | None
    now: datetime
    config: DecisionConfiguration
