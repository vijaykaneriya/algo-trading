"""
services/decision_rules/candidate_validity_rule.py

CandidateValidityRule — "Check Candidate Validity" / spec's "Reject
invalid instruments." DecisionEngine looks the candidate up (by
request.symbol) from the Market Scanner's get_candidates()/get_rejected()
BEFORE the pipeline runs and hands the result through DecisionContext —
this rule just interprets what was found:

CandidateInstrument already carries a validation_status and
rejected_filters (Step 10.6) — DecisionEngine populates
context.candidate from EITHER the scanner's accepted or rejected list
(whichever has a match for request.symbol), OR from a caller-supplied
DecisionRequest.resolved_candidate (Instrument Selection & Option
Resolution Framework — see decision.py's docstring), so this rule only
needs to read that status, not re-derive it:

  - Found with validation_status ACCEPTED -> valid.
  - Found with validation_status REJECTED -> invalid, using the
    scanner's own rejected_filters as the reason (an attributable "why").
  - Not found in either list -> invalid, "never seen by the scanner" —
    an honest absence is treated the same as invalid rather than
    silently assumed fine, since nothing here can vouch for an
    instrument the scanner hasn't evaluated at all. Exception:
    request.is_option_trade=False (a direct underlying/index trade) has
    no option contract to validate in the first place — this check
    doesn't conceptually apply, so it passes rather than rejecting for a
    reason that was never real to begin with.
"""

from src.domain.entities.candidate_instrument import ValidationStatus
from src.domain.entities.decision import DecisionRequest, DecisionRuleResult
from src.domain.interfaces.decision_rule import DecisionRule
from src.services.decision_context import DecisionContext


class CandidateValidityRule(DecisionRule):
    @property
    def name(self) -> str:
        return "Candidate Validity"

    def check(self, request: DecisionRequest, context: DecisionContext) -> DecisionRuleResult:
        if not request.is_option_trade:
            return DecisionRuleResult(passed=True)

        candidate = context.candidate
        if candidate is None:
            return DecisionRuleResult(passed=False, reason="Instrument not present in current scanner output")
        if candidate.validation_status != ValidationStatus.ACCEPTED:
            reasons = ", ".join(candidate.rejected_filters) or "unknown"
            return DecisionRuleResult(passed=False, reason=f"Scanner rejected this instrument ({reasons})")
        return DecisionRuleResult(passed=True)
