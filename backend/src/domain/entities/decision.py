"""
domain/entities/decision.py

DecisionRequest — the "Strategy Signal" input to the Decision Engine,
pushed in via POST /decision/evaluate rather than pulled from SignalEngine.
Why pushed, not pulled: SignalEngine (Step 9) has no "current signal"
getter — evaluate() is a pure per-call computation that returns a
StrategyResult to whichever caller invoked it; there is no persisted
state to poll. The Decision Engine's other inputs (scanner candidate,
market context, position/orders/wallet) genuinely ARE queryable state on
already-running singletons, so those are pulled internally (see
DecisionEngine) — only the signal itself is supplied by the caller, who
is the only party holding a fresh one.

underlying is carried explicitly here (not derived by parsing
CandidateInstrument.trading_symbol's display-string format) because
CandidateInstrument (Step 10.6) has no dedicated underlying field —
parsing a string another module builds only for logging/display would be
fragile; the caller already knows which underlying it's trading.

DecisionRuleResult mirrors RuleResult (Step 11) / FilterResult (Step
10.6) with one addition: `wait`. A failed rule normally means REJECTED,
but the Duplicate/Cooldown rule's failure means "not now, maybe later" —
`wait=True` lets DecisionPipeline map that one failure to WAIT instead
of REJECTED without a special case in the pipeline itself (see
services/decision_pipeline.py).

resolved_candidate / is_option_trade (Instrument Selection & Option
Resolution Framework): before this addition, DecisionEngine.evaluate()
always looked `request.symbol` up in the Market Scanner's own candidate
pool (services/decision_engine.py::_find_candidate) — correct only when
the caller already knows `symbol` is a real, scanner-visible option
`trading_symbol`. A caller that has already resolved a real option
contract itself (InstrumentResolutionService, see decision_monitor.py)
sets `resolved_candidate` so DecisionEngine trusts it directly instead
of re-deriving it from the (single-underlying) Scanner pool.
`is_option_trade=False` is for the other real case: a direct
underlying/index trade has no option contract to validate at all — set
it False so the option-specific rules (CandidateValidityRule/
ExpiredContractRule/StaleDataRule) skip cleanly rather than either
rejecting (nothing to find) or being fed fabricated option data just to
satisfy a check that doesn't conceptually apply.
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum

from src.domain.entities.candidate_instrument import CandidateInstrument
from src.domain.entities.signal import SignalType


class DecisionStatus(str, Enum):
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    WAIT = "WAIT"
    HOLD = "HOLD"


@dataclass(frozen=True, slots=True)
class DecisionRequest:
    """A proposed trade signal, as the Decision Engine needs to see it."""

    strategy_name: str
    underlying: str
    symbol: str  # the option contract's trading_symbol — matches CandidateInstrument.trading_symbol / Position.symbol
    signal_type: SignalType
    signal_timestamp: datetime  # the candle timestamp the signal came from — for duplicate-signal detection
    requested_at: datetime  # wall-clock time of this evaluate() call
    reasons: list[str] = field(default_factory=list)
    strategy_confidence: float | None = None  # 0-100, optional — the strategy's own confidence in this signal
    resolved_candidate: CandidateInstrument | None = None  # pre-resolved real option contract — see module docstring
    is_option_trade: bool = True  # False bypasses the option-specific decision rules for a direct underlying/index trade


@dataclass(frozen=True, slots=True)
class DecisionRuleResult:
    """What one DecisionRule.check() call decides."""

    passed: bool
    reason: str | None = None
    wait: bool = False  # if True and passed=False, the failure means WAIT rather than REJECTED
