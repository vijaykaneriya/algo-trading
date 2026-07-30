"""
services/decision_rules/stale_data_rule.py

StaleDataRule — spec's "Reject stale market data." Checks the
candidate's own timestamp (when the Market Scanner last had live/fresh
data for it — see CandidateInstrument, Step 10.6) against
config.stale_data_max_age_seconds. Distinct from FreshDataFilter inside
the Market Scanner's own pipeline: that filter already gates what makes
it into get_candidates() at all, but time passes between a scanner run
and a decision request arriving — this rule re-checks freshness at the
moment of DECISION, which can meaningfully differ from the moment of
SCAN.
"""

from src.domain.entities.decision import DecisionRequest, DecisionRuleResult
from src.domain.interfaces.decision_rule import DecisionRule
from src.services.decision_context import DecisionContext


class StaleDataRule(DecisionRule):
    @property
    def name(self) -> str:
        return "Stale Data"

    def check(self, request: DecisionRequest, context: DecisionContext) -> DecisionRuleResult:
        if context.candidate is None or context.candidate.timestamp is None:
            return DecisionRuleResult(passed=True)

        age_seconds = (context.now - context.candidate.timestamp).total_seconds()
        if age_seconds > context.config.stale_data_max_age_seconds:
            return DecisionRuleResult(
                passed=False,
                reason=f"Candidate data age {age_seconds:.1f}s exceeds maximum {context.config.stale_data_max_age_seconds:.1f}s",
            )
        return DecisionRuleResult(passed=True)
