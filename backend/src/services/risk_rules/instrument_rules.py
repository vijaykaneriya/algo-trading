"""
services/risk_rules/instrument_rules.py

Rules that check the shape of the SPECIFIC instrument being traded —
lots, capital committed, premium band, allow/block lists — all read
from TradeRequest's Step 10.9 fields (underlying, lot_size) and
RiskManagerConfig's new instrument-level limits. Distinct from
trade_size_rules.py (Step 11), which checks raw quantity/account-relative
risk percentage, not instrument-specific caps.
"""

from src.domain.entities.risk import RiskContext, RuleResult, TradeRequest
from src.domain.interfaces.risk_rule import RiskRule
from src.services.risk_manager_config import RiskManagerConfig


class MaxLotsRule(RiskRule):
    """Rejects a trade whose quantity, expressed in lots, exceeds the configured maximum."""

    def __init__(self, config: RiskManagerConfig) -> None:
        self._config = config

    @property
    def name(self) -> str:
        return "Maximum Lots"

    def check(self, request: TradeRequest, context: RiskContext) -> RuleResult:
        lot_size = max(request.lot_size, 1)
        lots = request.quantity / lot_size
        if lots > self._config.max_lots:
            return RuleResult(allowed=False, reason=f"{lots:g} lots exceeds maximum {self._config.max_lots}")
        return RuleResult(allowed=True)


class MaxCapitalPerTradeRule(RiskRule):
    """Rejects a trade whose total premium cost exceeds the configured maximum capital per trade."""

    def __init__(self, config: RiskManagerConfig) -> None:
        self._config = config

    @property
    def name(self) -> str:
        return "Maximum Capital Per Trade"

    def check(self, request: TradeRequest, context: RiskContext) -> RuleResult:
        cost = request.reference_price * request.quantity
        if cost > self._config.max_capital_per_trade:
            return RuleResult(
                allowed=False,
                reason=f"Trade capital {cost:.2f} exceeds maximum {self._config.max_capital_per_trade:.2f}",
            )
        return RuleResult(allowed=True)


class PremiumBoundsRule(RiskRule):
    """Rejects a trade whose reference (premium) price falls outside the configured [min_premium, max_premium] band."""

    def __init__(self, config: RiskManagerConfig) -> None:
        self._config = config

    @property
    def name(self) -> str:
        return "Premium Bounds"

    def check(self, request: TradeRequest, context: RiskContext) -> RuleResult:
        price = request.reference_price
        if price < self._config.min_premium or price > self._config.max_premium:
            return RuleResult(
                allowed=False,
                reason=f"Premium {price:.2f} outside [{self._config.min_premium:.2f}, {self._config.max_premium:.2f}]",
            )
        return RuleResult(allowed=True)


class InstrumentAllowBlockRule(RiskRule):
    """
    Rejects a trade whose symbol or underlying is on the configured block
    list, or — if an allow list is configured (non-empty) — isn't on it.
    Both lists check symbol AND underlying so an operator can block/allow
    at either granularity (e.g. block one specific contract, or an entire
    underlying) without two separate rules.
    """

    def __init__(self, config: RiskManagerConfig) -> None:
        self._config = config

    @property
    def name(self) -> str:
        return "Instrument Allow/Block List"

    def check(self, request: TradeRequest, context: RiskContext) -> RuleResult:
        if request.symbol in self._config.blocked_instruments or request.underlying in self._config.blocked_instruments:
            return RuleResult(allowed=False, reason=f"'{request.symbol}' is on the blocked instruments list")

        if self._config.allowed_instruments and not (
            request.symbol in self._config.allowed_instruments or request.underlying in self._config.allowed_instruments
        ):
            return RuleResult(allowed=False, reason=f"'{request.symbol}' is not on the allowed instruments list")

        return RuleResult(allowed=True)
