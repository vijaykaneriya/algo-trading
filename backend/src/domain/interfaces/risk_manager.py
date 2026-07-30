"""
domain/interfaces/risk_manager.py

IRiskManager — what a future orchestrator (Decision Engine -> Risk
Management Engine -> Order Execution Engine) depends on. RiskManager is
the only implementation today; the interface exists so that dependency
stays on an abstraction, matching IBroker's pattern from Step 10 and
every prior Strategy-pattern interface in this codebase.

Step 10.9 additions (on_event/get_history/get_current_limits) are new
abstract methods, not a breaking change to the three from Step 11:
validate()/record_trade_closed()/get_violations() keep their exact
signatures and behavior contracts. Adding new abstract methods is safe
here specifically because RiskManager is the sole implementation (no
second class anywhere in this codebase implements IRiskManager) — there
is nothing else this could break.
"""

from abc import ABC, abstractmethod
from collections.abc import Callable
from datetime import datetime

from src.domain.entities.risk import RiskContext, RiskDecision, RiskLimitsSnapshot, TradeRequest
from src.domain.entities.risk_event import RiskEvent

RiskEventCallback = Callable[[RiskEvent], None]


class IRiskManager(ABC):
    """Decides whether a proposed trade is allowed, before it ever reaches a broker."""

    @abstractmethod
    async def validate(self, request: TradeRequest, context: RiskContext) -> RiskDecision:
        """
        Evaluate every registered rule and return the combined decision
        (APPROVED / REJECTED / WAIT). Not a dry run — an APPROVED decision
        fires each rule's on_trade_opened() hook. Every rule is evaluated
        (Step 10.9: no longer short-circuits internally) so RiskDecision.rule_results
        reports every rule's outcome; `.rule`/`.reason` still report the
        first blocking one, exactly as in Step 11.
        """
        raise NotImplementedError

    @abstractmethod
    def record_trade_closed(self, symbol: str, net_pnl: float, closed_at: datetime) -> None:
        """Report a trade's outcome so rules like CooldownRule can react to it (e.g. a loss)."""
        raise NotImplementedError

    @abstractmethod
    def get_violations(self) -> list[RiskDecision]:
        """Every rejection ever issued, oldest first."""
        raise NotImplementedError

    @abstractmethod
    def on_event(self, callback: RiskEventCallback) -> None:
        """Register a callback fired for every RiskEvent (Step 10.9)."""
        raise NotImplementedError

    @abstractmethod
    def get_history(self, limit: int | None = None) -> list[RiskDecision]:
        """Every decision ever issued (approvals and rejections), oldest first, optionally capped (Step 10.9)."""
        raise NotImplementedError

    @abstractmethod
    def get_current_limits(self) -> RiskLimitsSnapshot | None:
        """Remaining daily/margin/exposure headroom as of the most recent validate() call, or None before the first one (Step 10.9)."""
        raise NotImplementedError
