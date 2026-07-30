"""
services/risk_rules/margin_rules.py

Margin rules beyond Step 11's exact MarginCheckRule (portfolio_rules.py,
untouched). Both new rules default to behaving as a no-op (margin_buffer_percent=0,
max_margin_usage_percent=100) so registering them changes nothing until
configured.
"""

from src.domain.entities.risk import RiskContext, RuleResult, TradeRequest
from src.domain.interfaces.risk_rule import RiskRule
from src.services.risk_manager_config import RiskManagerConfig


class MarginBufferRule(RiskRule):
    """
    A stricter margin check than MarginCheckRule: requires available margin
    to cover the trade's cost PLUS a configurable safety buffer, so a
    string of approvals doesn't leave the account running exactly at zero
    spare margin. With margin_buffer_percent=0 (default) this is
    functionally identical to MarginCheckRule and never rejects anything
    that rule wouldn't already have caught.
    """

    def __init__(self, config: RiskManagerConfig) -> None:
        self._config = config

    @property
    def name(self) -> str:
        return "Margin Buffer"

    def check(self, request: TradeRequest, context: RiskContext) -> RuleResult:
        cost = request.reference_price * request.quantity
        required = cost * (1 + self._config.margin_buffer_percent / 100)
        if required > context.available_margin:
            return RuleResult(
                allowed=False,
                reason=(
                    f"Insufficient margin with buffer: need {required:.2f} "
                    f"(cost {cost:.2f} + {self._config.margin_buffer_percent:.2f}% buffer), "
                    f"available {context.available_margin:.2f}"
                ),
            )
        return RuleResult(allowed=True)


class MarginUsagePercentRule(RiskRule):
    """Rejects a trade that would push blocked margin beyond the configured % of net worth."""

    def __init__(self, config: RiskManagerConfig) -> None:
        self._config = config

    @property
    def name(self) -> str:
        return "Maximum Margin Usage"

    def check(self, request: TradeRequest, context: RiskContext) -> RuleResult:
        if context.net_worth <= 0:
            return RuleResult(allowed=True)
        cost = request.reference_price * request.quantity
        projected_usage_percent = (context.blocked_margin + cost) / context.net_worth * 100
        if projected_usage_percent > self._config.max_margin_usage_percent:
            return RuleResult(
                allowed=False,
                reason=f"Margin usage {projected_usage_percent:.2f}% would exceed maximum {self._config.max_margin_usage_percent:.2f}%",
            )
        return RuleResult(allowed=True)
