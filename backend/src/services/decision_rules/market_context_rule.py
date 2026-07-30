"""
services/decision_rules/market_context_rule.py

MarketContextRule — "Check Market Context," the pipeline's first rule
stage. Two independent gates from the Market Context Engine's own
output (Step 10.7), read only via ContextSnapshot — this rule computes
nothing itself:

  - status == UNFAVORABLE is this engine's read of the spec's "Market
    Context status is BLOCK" — Step 10.7 has no state literally named
    BLOCK; UNFAVORABLE is its most-restrictive equivalent.
  - trading_window == BLOCKED is the session-boundary rule (spec's
    "Respect trading session rules") — kept as part of the SAME rule
    rather than a separate one because both concern the same pipeline
    stage ("Check Market Context") in the spec's diagram.
  - session not in config.allowed_sessions is the spec's separate
    "Allowed Trading Sessions" configuration example — a Decision
    Engine deployment can be MORE conservative than the Context Engine's
    own BLOCKED/CAUTION/ALLOWED read (e.g. excluding OPENING/CLOSING
    even though those aren't BLOCKED), without touching Step 10.7.

Missing market_context (Market Context Engine hasn't completed its first
refresh() yet) fails safe: no context to evaluate against means this
rule cannot confirm favorable conditions, so it rejects rather than
silently approving into an unknown market state.
"""

from src.domain.entities.context_score import ContextStatus
from src.domain.entities.decision import DecisionRequest, DecisionRuleResult
from src.domain.entities.market_session import TradingWindowStatus
from src.domain.interfaces.decision_rule import DecisionRule
from src.services.decision_context import DecisionContext


class MarketContextRule(DecisionRule):
    @property
    def name(self) -> str:
        return "Market Context"

    def check(self, request: DecisionRequest, context: DecisionContext) -> DecisionRuleResult:
        if context.market_context is None:
            return DecisionRuleResult(passed=False, reason="Market context not yet available")

        snapshot = context.market_context
        if snapshot.status == ContextStatus.UNFAVORABLE:
            return DecisionRuleResult(passed=False, reason=f"Market context status is {snapshot.status.value}")
        if snapshot.trading_window == TradingWindowStatus.BLOCKED:
            return DecisionRuleResult(passed=False, reason="Trading window is BLOCKED")
        if snapshot.session not in context.config.allowed_sessions:
            return DecisionRuleResult(passed=False, reason=f"Session {snapshot.session.value} is not an allowed trading session")
        return DecisionRuleResult(passed=True)
