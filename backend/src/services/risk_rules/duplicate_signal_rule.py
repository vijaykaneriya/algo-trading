"""
services/risk_rules/duplicate_signal_rule.py

DuplicateSignalRule — ignores a repeat validate() call for the same
symbol and the same signal candle.

This is the one rule that deliberately breaks the "check() never mutates"
convention documented in domain/interfaces/risk_rule.py. The other
stateful rules (Cooldown, DailyTradeLimit) update their state only via
lifecycle hooks because they depend on whether a trade was ultimately
approved or how it later closed — facts check() alone can't know.
Duplicate-signal detection is different: the act of being asked to
validate a given (symbol, signal candle) pair IS the event being
deduplicated, independent of whatever any other rule decides about it.
Recording "seen" only on approval would defeat the purpose — a request
that's already been rejected once for a different reason would then be
free to run the gauntlet again on retry.
"""

from datetime import datetime

from src.domain.entities.risk import RiskContext, RuleResult, TradeRequest
from src.domain.interfaces.risk_rule import RiskRule


class DuplicateSignalRule(RiskRule):
    """Rejects a second validate() call for the same symbol + signal candle."""

    def __init__(self) -> None:
        self._last_seen_candle: dict[str, datetime] = {}

    @property
    def name(self) -> str:
        return "Duplicate Signal"

    def check(self, request: TradeRequest, context: RiskContext) -> RuleResult:
        last_seen = self._last_seen_candle.get(request.symbol)
        if last_seen == request.signal_timestamp:
            return RuleResult(
                allowed=False,
                reason=f"Duplicate signal for '{request.symbol}' at candle {request.signal_timestamp.isoformat()}",
            )
        self._last_seen_candle[request.symbol] = request.signal_timestamp
        return RuleResult(allowed=True)
