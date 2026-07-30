"""
services/risk_rules/portfolio_rules.py

Rules that check the account/portfolio snapshot in RiskContext — no
internal state of their own, no history, just "is the account in a shape
that permits this trade right now."

Step 10.9 additions (MaxDailyProfitLockRule onward): every new rule here
reads a RiskContext field that defaults to 0/empty and a RiskManagerConfig
field that defaults to "effectively disabled" (see that file) — so
registering them is safe even before an operator has configured the new
limits; they simply never trigger until POST /risk/config sets a real
value.
"""

from src.domain.entities.risk import RiskContext, RuleResult, TradeRequest
from src.domain.interfaces.risk_rule import RiskRule
from src.services.risk_manager_config import RiskManagerConfig


class MaxOpenPositionsRule(RiskRule):
    """Rejects a new trade once the account already holds `max_open_positions` open positions."""

    def __init__(self, config: RiskManagerConfig) -> None:
        self._config = config

    @property
    def name(self) -> str:
        return "Maximum Open Positions"

    def check(self, request: TradeRequest, context: RiskContext) -> RuleResult:
        if context.open_positions_count >= self._config.max_open_positions:
            return RuleResult(
                allowed=False,
                reason=f"Open positions ({context.open_positions_count}) at limit ({self._config.max_open_positions})",
            )
        return RuleResult(allowed=True)


class MaxDailyLossRule(RiskRule):
    """
    Rejects all NEW trades once today's realised loss exceeds the limit.
    Existing open positions are untouched — this rule only gates entries;
    exits are the broker's concern (target/stop-loss/manual/market-close).
    """

    def __init__(self, config: RiskManagerConfig) -> None:
        self._config = config

    @property
    def name(self) -> str:
        return "Maximum Daily Loss"

    def check(self, request: TradeRequest, context: RiskContext) -> RuleResult:
        if context.realised_pnl_today <= -self._config.max_daily_loss:
            return RuleResult(
                allowed=False,
                reason=(
                    f"Daily loss limit exceeded: realised {context.realised_pnl_today:.2f}, "
                    f"limit -{self._config.max_daily_loss:.2f}"
                ),
            )
        return RuleResult(allowed=True)


class MarginCheckRule(RiskRule):
    """Verifies available virtual balance covers the trade's notional cost."""

    @property
    def name(self) -> str:
        return "Margin Check"

    def check(self, request: TradeRequest, context: RiskContext) -> RuleResult:
        cost = request.reference_price * request.quantity
        if cost > context.available_margin:
            return RuleResult(
                allowed=False,
                reason=f"Insufficient margin: need {cost:.2f}, available {context.available_margin:.2f}",
            )
        return RuleResult(allowed=True)


class MaxDailyProfitLockRule(RiskRule):
    """
    Locks in today's profit once it reaches the configured target — rejects
    all NEW trades for the rest of the day (spec's "Maximum Daily Profit
    Lock" under Portfolio and "Daily Profit Target" under Daily Limits are
    the same concept; one rule covers both rather than duplicating it).
    Disabled when max_daily_profit is 0 (the default) — a real profit-lock
    target is always positive.
    """

    def __init__(self, config: RiskManagerConfig) -> None:
        self._config = config

    @property
    def name(self) -> str:
        return "Maximum Daily Profit Lock"

    def check(self, request: TradeRequest, context: RiskContext) -> RuleResult:
        if self._config.max_daily_profit <= 0:
            return RuleResult(allowed=True)
        if context.realised_pnl_today >= self._config.max_daily_profit:
            return RuleResult(
                allowed=False,
                reason=(
                    f"Daily profit target reached: realised {context.realised_pnl_today:.2f}, "
                    f"target {self._config.max_daily_profit:.2f} — trading locked for today"
                ),
            )
        return RuleResult(allowed=True)


class MaxDrawdownRule(RiskRule):
    """Rejects new trades once today's drawdown from the daily peak equity exceeds the configured percentage."""

    def __init__(self, config: RiskManagerConfig) -> None:
        self._config = config

    @property
    def name(self) -> str:
        return "Maximum Drawdown"

    def check(self, request: TradeRequest, context: RiskContext) -> RuleResult:
        if context.daily_peak_equity <= 0:
            return RuleResult(allowed=True)
        drawdown_percent = max(0.0, (context.daily_peak_equity - context.net_worth) / context.daily_peak_equity * 100)
        if drawdown_percent > self._config.max_drawdown_percent:
            return RuleResult(
                allowed=False,
                reason=f"Drawdown {drawdown_percent:.2f}% exceeds maximum {self._config.max_drawdown_percent:.2f}%",
            )
        return RuleResult(allowed=True)


class MaxPortfolioExposureRule(RiskRule):
    """Rejects a trade that would push total open-position notional value beyond the configured % of net worth."""

    def __init__(self, config: RiskManagerConfig) -> None:
        self._config = config

    @property
    def name(self) -> str:
        return "Maximum Portfolio Exposure"

    def check(self, request: TradeRequest, context: RiskContext) -> RuleResult:
        if context.net_worth <= 0:
            return RuleResult(allowed=True)
        projected_notional = context.total_position_notional + request.reference_price * request.quantity
        exposure_percent = projected_notional / context.net_worth * 100
        if exposure_percent > self._config.max_portfolio_exposure_percent:
            return RuleResult(
                allowed=False,
                reason=f"Portfolio exposure {exposure_percent:.2f}% would exceed maximum {self._config.max_portfolio_exposure_percent:.2f}%",
            )
        return RuleResult(allowed=True)


class MaxCapitalAllocationRule(RiskRule):
    """
    Rejects a trade that would push blocked (deployed) margin beyond the
    configured % of net worth — distinct from MaxPortfolioExposureRule:
    exposure tracks notional position VALUE, this tracks actual CAPITAL
    committed (blocked_margin), which can diverge once margin/leverage
    concepts differ from raw notional (they coincide for this system's
    long-options-only positions today, but the two rules stay independent
    so a future leveraged-product addition doesn't need a new rule).
    """

    def __init__(self, config: RiskManagerConfig) -> None:
        self._config = config

    @property
    def name(self) -> str:
        return "Maximum Capital Allocation"

    def check(self, request: TradeRequest, context: RiskContext) -> RuleResult:
        if context.net_worth <= 0:
            return RuleResult(allowed=True)
        projected_blocked = context.blocked_margin + request.reference_price * request.quantity
        allocation_percent = projected_blocked / context.net_worth * 100
        if allocation_percent > self._config.max_capital_allocation_percent:
            return RuleResult(
                allowed=False,
                reason=f"Capital allocation {allocation_percent:.2f}% would exceed maximum {self._config.max_capital_allocation_percent:.2f}%",
            )
        return RuleResult(allowed=True)


class MaxOpenOrdersRule(RiskRule):
    """Rejects a new trade once the account already has `max_open_orders` orders outstanding (pending/open)."""

    def __init__(self, config: RiskManagerConfig) -> None:
        self._config = config

    @property
    def name(self) -> str:
        return "Maximum Open Orders"

    def check(self, request: TradeRequest, context: RiskContext) -> RuleResult:
        if context.open_orders_count >= self._config.max_open_orders:
            return RuleResult(
                allowed=False,
                reason=f"Open orders ({context.open_orders_count}) at limit ({self._config.max_open_orders})",
            )
        return RuleResult(allowed=True)
