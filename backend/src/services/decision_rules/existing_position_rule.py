"""
services/decision_rules/existing_position_rule.py

ExistingPositionRule — "Check Existing Position" / spec's "Prevent
repeated entries for the same instrument." context.current_position is
looked up by DecisionEngine from IBroker.get_open_positions() (read-only
— this rule and DecisionEngine never call place_order() or any other
mutating IBroker method) before the pipeline runs, matching request.symbol
against Position.symbol.
"""

from src.domain.entities.decision import DecisionRequest, DecisionRuleResult
from src.domain.interfaces.decision_rule import DecisionRule
from src.services.decision_context import DecisionContext


class ExistingPositionRule(DecisionRule):
    @property
    def name(self) -> str:
        return "Existing Position"

    def check(self, request: DecisionRequest, context: DecisionContext) -> DecisionRuleResult:
        if context.current_position is not None:
            return DecisionRuleResult(passed=False, reason=f"Position already open for '{request.symbol}'")
        return DecisionRuleResult(passed=True)
