"""
services/risk_rules/trade_size_rules.py

Rules that check the shape of the proposed trade itself, independent of
account state.
"""

from src.domain.entities.risk import RiskContext, RuleResult, TradeRequest
from src.domain.interfaces.risk_rule import RiskRule
from src.services.risk_manager_config import RiskManagerConfig


class MaxQuantityRule(RiskRule):
    """Rejects a trade whose quantity exceeds the configured maximum."""

    def __init__(self, config: RiskManagerConfig) -> None:
        self._config = config

    @property
    def name(self) -> str:
        return "Maximum Quantity"

    def check(self, request: TradeRequest, context: RiskContext) -> RuleResult:
        if request.quantity > self._config.max_quantity:
            return RuleResult(
                allowed=False,
                reason=f"Quantity {request.quantity} exceeds maximum {self._config.max_quantity}",
            )
        return RuleResult(allowed=True)


class MaxRiskPerTradeRule(RiskRule):
    """
    Rejects a trade whose potential loss (if its stop-loss is hit) exceeds
    a configured percentage of account net worth. Potential loss, not
    notional exposure — a 2%-of-equity risk limit is about how much you
    can lose, not how much premium you're paying.
    """

    def __init__(self, config: RiskManagerConfig) -> None:
        self._config = config

    @property
    def name(self) -> str:
        return "Maximum Risk Per Trade"

    def check(self, request: TradeRequest, context: RiskContext) -> RuleResult:
        risk_amount = request.reference_price * (request.stop_loss_percent / 100) * request.quantity
        max_allowed = context.net_worth * (self._config.max_risk_per_trade_percent / 100)
        if risk_amount > max_allowed:
            return RuleResult(
                allowed=False,
                reason=(
                    f"Risk {risk_amount:.2f} exceeds {self._config.max_risk_per_trade_percent}% "
                    f"of net worth ({max_allowed:.2f})"
                ),
            )
        return RuleResult(allowed=True)
