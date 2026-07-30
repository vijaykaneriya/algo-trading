"""
services/risk_rules/position_rules.py

Position-level checks beyond count (MaxOpenPositionsRule, portfolio_rules.py)
and same-candle dedup (DuplicateSignalRule, duplicate_signal_rule.py) —
both untouched. These read RiskContext.open_position_symbols/open_order_symbols
(sets the caller builds from the broker's current positions/orders; see
routes/risk.py), giving the Risk Management Engine its OWN defense-in-depth
check for "already have a position here," independent of whatever the
Decision Engine's ExistingPositionRule (Step 10.8) already caught upstream
— the spec explicitly wants this checked again at this layer, and a
second, independently-wired check is exactly what "defense in depth"
means: it still catches the case if the two engines are ever wired with
different position sources, or Decision Engine is bypassed entirely.

PendingOrderRule is this module's WAIT case (mirroring
DecisionRuleResult.wait from Step 10.8): an outstanding, not-yet-filled
order for the same symbol isn't a hard rejection — it may fill or cancel
imminently — so a fresh request for that symbol should wait rather than
be rejected outright.

Overlapping/opposite-position rules (spec: "Future support for hedging")
are deliberately not implemented — there is no concept of a hedge/spread
position anywhere else in this codebase (PaperBroker/DhanBroker only
model single-leg long positions) to check against.
"""

from src.domain.entities.risk import RiskContext, RuleResult, TradeRequest
from src.domain.interfaces.risk_rule import RiskRule


class DuplicatePositionRule(RiskRule):
    """Rejects a trade if an open position already exists for this exact symbol."""

    @property
    def name(self) -> str:
        return "Duplicate Position"

    def check(self, request: TradeRequest, context: RiskContext) -> RuleResult:
        if request.symbol in context.open_position_symbols:
            return RuleResult(allowed=False, reason=f"Position already open for '{request.symbol}'")
        return RuleResult(allowed=True)


class PendingOrderRule(RiskRule):
    """WAITs (not REJECTS) a trade if an order is already outstanding for this exact symbol."""

    @property
    def name(self) -> str:
        return "Pending Order"

    def check(self, request: TradeRequest, context: RiskContext) -> RuleResult:
        if request.symbol in context.open_order_symbols:
            return RuleResult(allowed=False, wait=True, reason=f"An order is already pending for '{request.symbol}'")
        return RuleResult(allowed=True)
