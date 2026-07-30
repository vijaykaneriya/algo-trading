"""
domain/entities/decision_result.py

DecisionResult — the single, complete output of one DecisionEngine.evaluate()
call: exactly the spec's "Decision Result" field list. This is what a
future orchestrator reads to decide whether to build a RiskManager
TradeRequest (Step 11's own, narrower input shape) and call
IRiskManager.validate() — the Decision Engine never constructs a
TradeRequest itself (that needs a quantity and a stop-loss percent,
which are position-sizing concerns explicitly out of scope here).
"""

from dataclasses import dataclass, field
from datetime import date, datetime

from src.domain.entities.decision import DecisionStatus
from src.domain.entities.position import OptionType
from src.domain.entities.signal import SignalType


@dataclass(frozen=True, slots=True)
class DecisionResult:
    status: DecisionStatus
    instrument: str  # trading_symbol
    underlying: str
    expiry: date | None
    strike: float | None
    option_type: OptionType | None
    signal_direction: SignalType
    strategy_name: str
    decision_timestamp: datetime
    decision_reasons: list[str] = field(default_factory=list)
    context_score: float | None = None
    scanner_score: float | None = None
    confidence_score: float = 0.0
    reference_price: float | None = None  # the resolved candidate's LTP at decision time — see _build_result()
    security_id: str | None = None  # the resolved candidate's Dhan security_id — see _build_result()
    exchange_segment: str | None = None  # the resolved candidate's exchange segment — see _build_result()
