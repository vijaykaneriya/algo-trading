"""
services/risk_publisher.py

RiskPublisher — decides which RiskEvents one validate() call warrants.
Stateless, same "diff/classify and build events" shape as
ContextPublisher/DecisionPublisher (Steps 10.7/10.8).

RISK_APPROVED/RISK_REJECTED are direct reads of the final status.
RISK_LIMIT_REACHED/DAILY_LIMIT_REACHED fire alongside RISK_REJECTED when
the specific blocking rule is a hard-cap or daily-scoped rule (classified
by name — see _LIMIT_RULE_NAMES/_DAILY_RULE_NAMES below; a rule reporting
its own category would need a change to the RiskRule interface itself,
which Step 10.9 deliberately avoids touching). RISK_WARNING/MARGIN_LOW
are independent of the final status — they fire on approaching (not yet
breached) margin/exposure thresholds, checked directly against the
RiskContext regardless of whether this particular request passed.
"""

from src.domain.entities.risk import RiskContext, RiskDecision, RiskStatus, TradeRequest
from src.domain.entities.risk_event import RiskEvent, RiskEventType
from src.services.risk_manager_config import RiskManagerConfig

_LIMIT_RULE_NAMES = frozenset(
    {
        "Maximum Daily Loss", "Maximum Daily Profit Lock", "Maximum Drawdown", "Maximum Portfolio Exposure",
        "Maximum Capital Allocation", "Maximum Open Positions", "Maximum Open Orders", "Maximum Lots",
        "Maximum Capital Per Trade", "Premium Bounds", "Maximum Exposure Per Instrument",
        "Maximum Exposure Per Underlying", "Maximum Premium Exposure", "Maximum Margin Usage",
        "Maximum Consecutive Losses", "Maximum Consecutive Wins",
    }
)
_DAILY_RULE_NAMES = frozenset(
    {
        "Maximum Daily Loss", "Maximum Daily Profit Lock", "Daily Trade Limit",
        "Maximum Consecutive Losses", "Maximum Consecutive Wins",
    }
)


class RiskPublisher:
    def build_events(
        self, request: TradeRequest, context: RiskContext, decision: RiskDecision, config: RiskManagerConfig
    ) -> list[RiskEvent]:
        events: list[RiskEvent] = []

        if decision.status == RiskStatus.APPROVED:
            events.append(RiskEvent(RiskEventType.RISK_APPROVED, {"symbol": request.symbol, "risk_score": decision.risk_score}))
        elif decision.status == RiskStatus.REJECTED:
            events.append(
                RiskEvent(RiskEventType.RISK_REJECTED, {"symbol": request.symbol, "rule": decision.rule, "reason": decision.reason})
            )
            if decision.rule in _LIMIT_RULE_NAMES:
                events.append(RiskEvent(RiskEventType.RISK_LIMIT_REACHED, {"symbol": request.symbol, "rule": decision.rule}))
            if decision.rule in _DAILY_RULE_NAMES:
                events.append(RiskEvent(RiskEventType.DAILY_LIMIT_REACHED, {"symbol": request.symbol, "rule": decision.rule}))

        events.extend(self._check_warnings(request, context, config))
        return events

    @staticmethod
    def _check_warnings(request: TradeRequest, context: RiskContext, config: RiskManagerConfig) -> list[RiskEvent]:
        events: list[RiskEvent] = []
        if context.net_worth <= 0:
            return events

        margin_used_percent = (1 - context.available_margin / context.net_worth) * 100 if context.net_worth else 0.0
        if margin_used_percent >= config.margin_warning_threshold_percent:
            events.append(RiskEvent(RiskEventType.MARGIN_LOW, {"margin_used_percent": round(margin_used_percent, 2)}))
            events.append(RiskEvent(RiskEventType.RISK_WARNING, {"reason": "Margin usage approaching configured limit"}))

        if config.max_portfolio_exposure_percent < 10**11:
            exposure_percent = context.total_position_notional / context.net_worth * 100
            if exposure_percent >= config.exposure_warning_threshold_percent:
                events.append(
                    RiskEvent(RiskEventType.RISK_WARNING, {"reason": "Portfolio exposure approaching configured limit", "exposure_percent": round(exposure_percent, 2)})
                )

        return events
