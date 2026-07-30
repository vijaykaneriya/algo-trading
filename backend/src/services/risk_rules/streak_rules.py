"""
services/risk_rules/streak_rules.py

Consecutive win/loss streak limits — spec's "Daily Limits: Maximum
Consecutive Losses, Maximum Consecutive Wins." Read from
RiskContext.consecutive_losses/consecutive_wins (computed by the caller
from the broker's trade history; see routes/risk.py) rather than
tracked internally — unlike CooldownRule (timing_rules.py), which DOES
track its own post-loss timer via on_trade_closed(), because a streak is
inherently about the ORDER of recent closed trades, information this
engine only has if the caller supplies it (RiskManager never imports
IBroker/get_trades()).

Maximum Consecutive Wins exists because the spec explicitly asks for
it — the usual rationale is guarding against overconfidence-driven
position-size creep after a winning streak, not a P&L concern. Both
default to "effectively unlimited" (see RiskManagerConfig), so neither
does anything unless deliberately configured.
"""

from src.domain.entities.risk import RiskContext, RuleResult, TradeRequest
from src.domain.interfaces.risk_rule import RiskRule
from src.services.risk_manager_config import RiskManagerConfig


class MaxConsecutiveLossesRule(RiskRule):
    def __init__(self, config: RiskManagerConfig) -> None:
        self._config = config

    @property
    def name(self) -> str:
        return "Maximum Consecutive Losses"

    def check(self, request: TradeRequest, context: RiskContext) -> RuleResult:
        if context.consecutive_losses >= self._config.max_consecutive_losses:
            return RuleResult(
                allowed=False,
                reason=f"Consecutive losses ({context.consecutive_losses}) at limit ({self._config.max_consecutive_losses})",
            )
        return RuleResult(allowed=True)


class MaxConsecutiveWinsRule(RiskRule):
    def __init__(self, config: RiskManagerConfig) -> None:
        self._config = config

    @property
    def name(self) -> str:
        return "Maximum Consecutive Wins"

    def check(self, request: TradeRequest, context: RiskContext) -> RuleResult:
        if context.consecutive_wins >= self._config.max_consecutive_wins:
            return RuleResult(
                allowed=False,
                reason=f"Consecutive wins ({context.consecutive_wins}) at limit ({self._config.max_consecutive_wins})",
            )
        return RuleResult(allowed=True)
