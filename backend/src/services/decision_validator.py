"""
services/decision_validator.py

DecisionValidator — "Validate Input," the pipeline's first stage,
kept as its own spec-named component rather than folded into the
DecisionRule list: this checks structural correctness of the request
itself (are the required fields even present and sane), not a business
rule about market conditions or history. Same separation RiskManager and
ScannerPipeline draw between "is this input well-formed" and "does this
input pass our rules" — a malformed request should never even reach
DecisionRule.check() calls that assume well-formed data.
"""

from datetime import timedelta

from src.domain.entities.decision import DecisionRequest, DecisionRuleResult

_CLOCK_SKEW_TOLERANCE_SECONDS = 5.0


class DecisionValidator:
    def validate(self, request: DecisionRequest) -> DecisionRuleResult:
        if not request.symbol.strip():
            return DecisionRuleResult(passed=False, reason="Missing symbol")
        if not request.strategy_name.strip():
            return DecisionRuleResult(passed=False, reason="Missing strategy_name")
        if not request.underlying.strip():
            return DecisionRuleResult(passed=False, reason="Missing underlying")
        if request.signal_timestamp > request.requested_at + timedelta(seconds=_CLOCK_SKEW_TOLERANCE_SECONDS):
            return DecisionRuleResult(passed=False, reason="signal_timestamp is in the future")
        if request.strategy_confidence is not None and not (0 <= request.strategy_confidence <= 100):
            return DecisionRuleResult(passed=False, reason="strategy_confidence must be within [0, 100]")
        return DecisionRuleResult(passed=True)
