"""
services/risk_rules/exposure_rules.py

Per-instrument, per-underlying, and total-premium exposure caps —
reading RiskContext.exposure_per_instrument/exposure_per_underlying
(dicts the caller builds from currently open positions; see
routes/risk.py) rather than recomputing them here, keeping this rule
pure and stateless.

Per-sector exposure is explicitly out of scope (spec marks it "Future
ready") — RiskManagerConfig.max_exposure_per_sector exists but stays
None/unused; implementing it would need a sector-mapped instrument
master this engine has no input for.
"""

from src.domain.entities.risk import RiskContext, RuleResult, TradeRequest
from src.domain.interfaces.risk_rule import RiskRule
from src.services.risk_manager_config import RiskManagerConfig


class MaxExposurePerInstrumentRule(RiskRule):
    """Rejects a trade that would push total exposure to this exact symbol beyond the configured cap."""

    def __init__(self, config: RiskManagerConfig) -> None:
        self._config = config

    @property
    def name(self) -> str:
        return "Maximum Exposure Per Instrument"

    def check(self, request: TradeRequest, context: RiskContext) -> RuleResult:
        current = context.exposure_per_instrument.get(request.symbol, 0.0)
        projected = current + request.reference_price * request.quantity
        if projected > self._config.max_exposure_per_instrument:
            return RuleResult(
                allowed=False,
                reason=f"Exposure to '{request.symbol}' {projected:.2f} would exceed maximum {self._config.max_exposure_per_instrument:.2f}",
            )
        return RuleResult(allowed=True)


class MaxExposurePerUnderlyingRule(RiskRule):
    """Rejects a trade that would push total exposure to this underlying (across all its contracts) beyond the configured cap."""

    def __init__(self, config: RiskManagerConfig) -> None:
        self._config = config

    @property
    def name(self) -> str:
        return "Maximum Exposure Per Underlying"

    def check(self, request: TradeRequest, context: RiskContext) -> RuleResult:
        current = context.exposure_per_underlying.get(request.underlying, 0.0)
        projected = current + request.reference_price * request.quantity
        if projected > self._config.max_exposure_per_underlying:
            return RuleResult(
                allowed=False,
                reason=f"Exposure to '{request.underlying}' {projected:.2f} would exceed maximum {self._config.max_exposure_per_underlying:.2f}",
            )
        return RuleResult(allowed=True)


class MaxPremiumExposureRule(RiskRule):
    """Rejects a trade that would push total premium paid across all open option positions beyond the configured cap."""

    def __init__(self, config: RiskManagerConfig) -> None:
        self._config = config

    @property
    def name(self) -> str:
        return "Maximum Premium Exposure"

    def check(self, request: TradeRequest, context: RiskContext) -> RuleResult:
        projected = context.total_premium_exposure + request.reference_price * request.quantity
        if projected > self._config.max_premium_exposure:
            return RuleResult(
                allowed=False,
                reason=f"Total premium exposure {projected:.2f} would exceed maximum {self._config.max_premium_exposure:.2f}",
            )
        return RuleResult(allowed=True)
