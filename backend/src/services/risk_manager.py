"""
services/risk_manager.py

RiskManager — evaluates every registered RiskRule against a proposed
trade and returns a combined decision.

Why is this "completely independent of the Strategy Engine and Broker"?
  Grep this file: no import of IBroker, PaperBroker, SignalEngine, or
  TradingEngine anywhere. It only knows TradeRequest, RiskContext, and
  RiskRule — all pure domain types (plus its own RiskManagerConfig/
  RiskCache/RiskScorer/RiskPublisher collaborators, Step 10.9). Whoever
  orchestrates Decision Engine -> Risk Management Engine -> Order
  Execution Engine is responsible for turning an approved decision into
  a TradeRequest and an IBroker wallet/position snapshot into a
  RiskContext. RiskManager never reaches out to fetch either itself.

Step 10.9: why run every rule instead of short-circuiting?
  Step 11's short-circuit returned {allowed, rule, reason} — a single
  blocking reason, which is still exactly what `.rule`/`.reason` report
  (rules run in registration order, so the FIRST failure is still what's
  surfaced there — DI wiring priority in api/dependencies/risk.py is
  unchanged in meaning). But RiskDecision.rule_results now needs every
  rule's outcome, and check() is a documented pure predicate with no
  side effects — running the rest costs nothing observable and is
  what the spec's "Approved Rules / Rejected Rules" output requires.

Step 10.9: WAIT vs REJECTED.
  The first FAILING rule decides the outcome category: if it set
  wait=True (see RuleResult, domain/entities/risk.py — today only
  PendingOrderRule does), the decision is WAIT; otherwise REJECTED.
  Every one of Step 11's ten rules leaves wait at its default (False),
  so their rejections are still reported as REJECTED, unchanged.
"""

from datetime import date, datetime

from loguru import logger

from src.domain.entities.risk import (
    RiskContext,
    RiskDecision,
    RiskLimitsSnapshot,
    RiskRuleEvaluation,
    RiskStatus,
    RuleResult,
    TradeRequest,
)
from src.domain.entities.risk_event import RiskEvent
from src.domain.interfaces.risk_manager import IRiskManager, RiskEventCallback
from src.domain.interfaces.risk_rule import RiskRule
from src.services.risk_cache import RiskCache
from src.services.risk_manager_config import RiskManagerConfig
from src.services.risk_publisher import RiskPublisher
from src.services.risk_scorer import RiskScorer


class RiskManager(IRiskManager):
    """Runs a fixed, ordered set of RiskRule checks against every proposed trade."""

    def __init__(
        self,
        rules: list[RiskRule],
        config: RiskManagerConfig,
        cache: RiskCache | None = None,
        scorer: RiskScorer | None = None,
        publisher: RiskPublisher | None = None,
    ) -> None:
        if not rules:
            raise ValueError("RiskManager requires at least one RiskRule")
        self._rules = rules
        self._config = config
        self._cache = cache or RiskCache(config.cache_ttl_seconds, config.history_max_size)
        self._scorer = scorer or RiskScorer()
        self._publisher = publisher or RiskPublisher()

        self._violations: list[RiskDecision] = []  # unbounded — same contract as Step 11's get_violations()
        self._event_callbacks: list[RiskEventCallback] = []
        self._trades_today_count = 0
        self._trades_today_date: date | None = None

    async def validate(self, request: TradeRequest, context: RiskContext) -> RiskDecision:
        rule_results: list[RiskRuleEvaluation] = []
        first_failure: tuple[RiskRule, RuleResult] | None = None

        for rule in self._rules:
            result = rule.check(request, context)
            rule_results.append(RiskRuleEvaluation(rule=rule.name, allowed=result.allowed, reason=result.reason))
            if not result.allowed and first_failure is None:
                first_failure = (rule, result)

        if first_failure is not None:
            rule, result = first_failure
            status = RiskStatus.WAIT if result.wait else RiskStatus.REJECTED
            decision = self._build_decision(
                request, context, status, rule=rule.name, reason=result.reason, rule_results=rule_results
            )
            self._violations.append(decision)
            logger.warning(
                f"RiskManager: {status.value} | symbol={request.symbol} rule={rule.name} reason={result.reason}"
            )
        else:
            for rule in self._rules:
                rule.on_trade_opened(request)
            self._record_trade_opened_today(request.requested_at)
            decision = self._build_decision(
                request, context, RiskStatus.APPROVED, rule=None, reason=None, rule_results=rule_results
            )
            logger.info(f"RiskManager: approved | symbol={request.symbol} strategy={request.strategy_name}")

        self._cache.record_decision(decision)
        self._cache.set_portfolio_snapshot(context, request.requested_at)
        self._emit_all(self._publisher.build_events(request, context, decision, self._config))
        logger.debug(
            f"RiskManager: evaluation logged | symbol={request.symbol} status={decision.status.value} "
            f"risk_score={decision.risk_score} rules_evaluated={len(rule_results)}"
        )
        return decision

    def record_trade_closed(self, symbol: str, net_pnl: float, closed_at: datetime) -> None:
        for rule in self._rules:
            rule.on_trade_closed(symbol, net_pnl, closed_at)
        logger.debug(f"RiskManager: trade closed reported | symbol={symbol} net_pnl={net_pnl:.2f}")

    def get_violations(self) -> list[RiskDecision]:
        return list(self._violations)

    def on_event(self, callback: RiskEventCallback) -> None:
        self._event_callbacks.append(callback)

    def get_history(self, limit: int | None = None) -> list[RiskDecision]:
        return self._cache.get_history(limit)

    def get_current_limits(self) -> RiskLimitsSnapshot | None:
        context = self._cache.get_portfolio_snapshot()
        if context is None:
            return None
        return RiskLimitsSnapshot(
            remaining_daily_loss=self._remaining_daily_loss(context),
            remaining_daily_trades=self._remaining_daily_trades(),
            remaining_open_positions=max(0, self._config.max_open_positions - context.open_positions_count),
            remaining_margin=context.available_margin,
            portfolio_exposure_percent=self._portfolio_exposure_percent(context),
            consecutive_losses=context.consecutive_losses,
            consecutive_wins=context.consecutive_wins,
            is_stale=self._cache.is_snapshot_stale(),
            snapshot_timestamp=self._cache.get_snapshot_timestamp(),
        )

    def _build_decision(
        self,
        request: TradeRequest,
        context: RiskContext,
        status: RiskStatus,
        rule: str | None,
        reason: str | None,
        rule_results: list[RiskRuleEvaluation],
    ) -> RiskDecision:
        return RiskDecision(
            allowed=status == RiskStatus.APPROVED,
            rule=rule,
            reason=reason,
            timestamp=request.requested_at,
            status=status,
            rule_results=rule_results,
            risk_score=self._scorer.score(request, context, self._config),
            remaining_daily_loss=self._remaining_daily_loss(context),
            remaining_daily_trades=self._remaining_daily_trades(),
            remaining_margin=context.available_margin,
            portfolio_exposure_percent=self._portfolio_exposure_percent(context),
            trade_request=request,
        )

    def _remaining_daily_loss(self, context: RiskContext) -> float:
        if self._config.max_daily_loss <= 0:
            return 0.0
        loss_used = max(0.0, -context.realised_pnl_today)
        return max(0.0, self._config.max_daily_loss - loss_used)

    def _remaining_daily_trades(self) -> int:
        return max(0, self._config.max_daily_trades - self._trades_today_count)

    @staticmethod
    def _portfolio_exposure_percent(context: RiskContext) -> float:
        if context.net_worth <= 0:
            return 0.0
        return round(context.total_position_notional / context.net_worth * 100, 2)

    def _record_trade_opened_today(self, at: datetime) -> None:
        today = at.date()
        if self._trades_today_date != today:
            self._trades_today_date = today
            self._trades_today_count = 0
        self._trades_today_count += 1

    def _emit_all(self, events: list[RiskEvent]) -> None:
        for event in events:
            logger.debug(f"RiskManager: event {event.event_type.value} | {event.payload}")
            for callback in self._event_callbacks:
                try:
                    callback(event)
                except Exception as exc:
                    logger.error(f"RiskManager: on_event callback error: {exc}")
