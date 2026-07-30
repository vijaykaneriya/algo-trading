"""
services/decision_rules/expired_contract_rule.py

ExpiredContractRule — spec's "Reject expired contracts." Compares the
candidate's expiry date against the IST calendar date of the decision
(reusing the same fixed UTC+5:30 conversion every other date-sensitive
module in this codebase uses — see services/context_time_utils.py for
the canonical reasoning; duplicated here for the same module-boundary
respect, not imported cross-package).

Runs only when a candidate was actually found — CandidateValidityRule
(earlier in the pipeline) already rejects a missing candidate, so a
missing candidate reaching this rule can't happen in the assembled
pipeline, but this rule stays independently correct (passes rather than
crashing) if ever run standalone, e.g. in a unit test.
"""

from datetime import datetime, timedelta, timezone

from src.domain.entities.decision import DecisionRequest, DecisionRuleResult
from src.domain.interfaces.decision_rule import DecisionRule
from src.services.decision_context import DecisionContext

_IST_OFFSET = timedelta(hours=5, minutes=30)


class ExpiredContractRule(DecisionRule):
    @property
    def name(self) -> str:
        return "Expired Contract"

    def check(self, request: DecisionRequest, context: DecisionContext) -> DecisionRuleResult:
        if context.candidate is None:
            return DecisionRuleResult(passed=True)

        today_ist = (context.now.astimezone(timezone.utc) + _IST_OFFSET).date()
        if context.candidate.expiry < today_ist:
            return DecisionRuleResult(
                passed=False, reason=f"Contract expired on {context.candidate.expiry.isoformat()}"
            )
        return DecisionRuleResult(passed=True)
