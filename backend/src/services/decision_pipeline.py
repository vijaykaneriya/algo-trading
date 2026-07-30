"""
services/decision_pipeline.py

DecisionPipeline — the Pipeline Pattern implementation: an ordered list
of DecisionRule stages run against one request, short-circuiting on the
first failure — same reasoning as RiskManager (Step 11) and
ScannerPipeline (Step 10.6): later rules assume earlier ones already
passed (ExpiredContractRule and StaleDataRule both assume a candidate
exists, which CandidateValidityRule already checked), and a caller only
needs the first blocking reason.

The one addition beyond a plain pass/fail: a failing rule's `wait` flag
(see DecisionRuleResult) determines whether the pipeline's outcome is
WAIT or REJECTED — DecisionPipeline itself has no special-case logic for
which rule triggers which outcome; it just reads what the rule reported.

Rule order (constructor argument, wired in api/dependencies/decision.py)
matches the spec's pipeline diagram: Market Context -> Candidate
Validity -> Expired Contract -> Stale Data -> Existing Position ->
Duplicate Signal.
"""

from dataclasses import dataclass, field

from src.domain.entities.decision import DecisionRequest, DecisionStatus
from src.domain.interfaces.decision_rule import DecisionRule
from src.services.decision_context import DecisionContext


@dataclass(frozen=True, slots=True)
class PipelineOutcome:
    status: DecisionStatus  # APPROVED, REJECTED, or WAIT — never HOLD (decided before the pipeline runs)
    reasons: list[str] = field(default_factory=list)


class DecisionPipeline:
    def __init__(self, rules: list[DecisionRule]) -> None:
        if not rules:
            raise ValueError("DecisionPipeline requires at least one DecisionRule")
        self._rules = rules

    def run(self, request: DecisionRequest, context: DecisionContext) -> PipelineOutcome:
        for rule in self._rules:
            result = rule.check(request, context)
            if not result.passed:
                status = DecisionStatus.WAIT if result.wait else DecisionStatus.REJECTED
                reason = result.reason or f"{rule.name} check failed"
                return PipelineOutcome(status=status, reasons=[f"{rule.name}: {reason}"])
        return PipelineOutcome(status=DecisionStatus.APPROVED, reasons=["All decision rules passed"])
