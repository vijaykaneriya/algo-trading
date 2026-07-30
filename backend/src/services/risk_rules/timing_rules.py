"""
services/risk_rules/timing_rules.py

Rules gated on time: a configured intraday window, the exchange calendar,
a post-loss cooldown, and a daily trade cap. The latter two are the only
stateful rules in this module besides DuplicateSignalRule — each owns its
own state and updates it exclusively through the RiskRule lifecycle hooks
(see domain/interfaces/risk_rule.py), never inside check().

Step 10.9 additions (ExpiryDayRule onward): expiry-day awareness reads
RiskContext.is_weekly_expiry_day/is_monthly_expiry_day — booleans the
caller derives from the Market Context Engine's own ExpiryContext (Step
10.7), read-only, so this module never imports that engine directly and
stays exactly as decoupled as it was in Step 11.
"""

from datetime import date, datetime, timedelta

from src.domain.entities.risk import RiskContext, RuleResult, TradeRequest
from src.domain.interfaces.risk_rule import RiskRule
from src.services.risk_manager_config import RiskManagerConfig
from src.services.risk_rules._time_utils import ist_time_and_weekday


class TradingHoursRule(RiskRule):
    """Allows entries only inside a configured intraday window (e.g. 09:20-15:15 IST)."""

    def __init__(self, config: RiskManagerConfig) -> None:
        self._config = config

    @property
    def name(self) -> str:
        return "Trading Hours"

    def check(self, request: TradeRequest, context: RiskContext) -> RuleResult:
        current_time, _ = ist_time_and_weekday(request.requested_at)
        if not (self._config.trading_hours_start <= current_time <= self._config.trading_hours_end):
            return RuleResult(
                allowed=False,
                reason=(
                    f"Outside trading hours ({self._config.trading_hours_start}-"
                    f"{self._config.trading_hours_end} IST), current time {current_time}"
                ),
            )
        return RuleResult(allowed=True)


class MarketStatusRule(RiskRule):
    """
    Rejects entries when the exchange itself is closed — outside NSE hours
    or on a non-trading weekday. No holiday calendar (no database, no
    external data source in scope) — Mon-Fri + configured hours only, a
    documented simplification.
    """

    def __init__(self, config: RiskManagerConfig) -> None:
        self._config = config

    @property
    def name(self) -> str:
        return "Market Status"

    def check(self, request: TradeRequest, context: RiskContext) -> RuleResult:
        current_time, weekday = ist_time_and_weekday(request.requested_at)
        if weekday not in self._config.market_trading_days:
            return RuleResult(allowed=False, reason=f"Market closed — not a trading day (weekday={weekday})")
        if not (self._config.market_open_time <= current_time <= self._config.market_close_time):
            return RuleResult(
                allowed=False,
                reason=(
                    f"Market closed — outside {self._config.market_open_time}-"
                    f"{self._config.market_close_time} IST, current time {current_time}"
                ),
            )
        return RuleResult(allowed=True)


class CooldownRule(RiskRule):
    """After a losing trade on a symbol, blocks new entries on that same symbol for a configured period."""

    def __init__(self, config: RiskManagerConfig) -> None:
        self._config = config
        self._last_loss_at: dict[str, datetime] = {}

    @property
    def name(self) -> str:
        return "Cooldown"

    def check(self, request: TradeRequest, context: RiskContext) -> RuleResult:
        last_loss = self._last_loss_at.get(request.symbol)
        if last_loss is None:
            return RuleResult(allowed=True)

        cooldown_until = last_loss + timedelta(minutes=self._config.cooldown_minutes)
        if request.requested_at < cooldown_until:
            remaining = (cooldown_until - request.requested_at).total_seconds() / 60
            return RuleResult(
                allowed=False,
                reason=f"Cooldown active for '{request.symbol}' — {remaining:.1f} more minute(s) after last loss",
            )
        return RuleResult(allowed=True)

    def on_trade_closed(self, symbol: str, net_pnl: float, closed_at: datetime) -> None:
        if net_pnl < 0:
            self._last_loss_at[symbol] = closed_at


class DailyTradeLimitRule(RiskRule):
    """Rejects entries once the account has opened `max_daily_trades` trades today."""

    def __init__(self, config: RiskManagerConfig) -> None:
        self._config = config
        self._count = 0
        self._day: date | None = None  # date the counter belongs to; reset when it changes

    @property
    def name(self) -> str:
        return "Daily Trade Limit"

    def check(self, request: TradeRequest, context: RiskContext) -> RuleResult:
        self._roll_day_if_needed(request.requested_at)
        if self._count >= self._config.max_daily_trades:
            return RuleResult(
                allowed=False,
                reason=f"Daily trade limit reached ({self._count}/{self._config.max_daily_trades})",
            )
        return RuleResult(allowed=True)

    def on_trade_opened(self, request: TradeRequest) -> None:
        self._roll_day_if_needed(request.requested_at)
        self._count += 1

    def _roll_day_if_needed(self, at: datetime) -> None:
        today = at.date()
        if self._day != today:
            self._day = today
            self._count = 0


class ExpiryDayRule(RiskRule):
    """Rejects new entries on weekly/monthly expiry days if that day's trading is disabled in config."""

    def __init__(self, config: RiskManagerConfig) -> None:
        self._config = config

    @property
    def name(self) -> str:
        return "Expiry Day Trading"

    def check(self, request: TradeRequest, context: RiskContext) -> RuleResult:
        if context.is_monthly_expiry_day and not self._config.monthly_expiry_trading_allowed:
            return RuleResult(allowed=False, reason="Trading disabled on monthly expiry day")
        if context.is_weekly_expiry_day and not self._config.weekly_expiry_trading_allowed:
            return RuleResult(allowed=False, reason="Trading disabled on weekly expiry day")
        return RuleResult(allowed=True)


class IntradayOnlyRule(RiskRule):
    """When intraday_only is enabled, rejects any request whose TradeRequest.is_intraday is False."""

    def __init__(self, config: RiskManagerConfig) -> None:
        self._config = config

    @property
    def name(self) -> str:
        return "Intraday Only"

    def check(self, request: TradeRequest, context: RiskContext) -> RuleResult:
        if self._config.intraday_only and not request.is_intraday:
            return RuleResult(allowed=False, reason="Only intraday trades are permitted")
        return RuleResult(allowed=True)


class SquareOffWindowRule(RiskRule):
    """Rejects new entries within the configured buffer before square-off time — disabled when the buffer is 0."""

    def __init__(self, config: RiskManagerConfig) -> None:
        self._config = config

    @property
    def name(self) -> str:
        return "Square-Off Window"

    def check(self, request: TradeRequest, context: RiskContext) -> RuleResult:
        if self._config.square_off_buffer_minutes <= 0:
            return RuleResult(allowed=True)

        current_time, _ = ist_time_and_weekday(request.requested_at)
        window_start = (
            datetime.combine(request.requested_at.date(), self._config.square_off_time)
            - timedelta(minutes=self._config.square_off_buffer_minutes)
        ).time()
        if window_start <= current_time <= self._config.square_off_time:
            return RuleResult(
                allowed=False,
                reason=f"Within {self._config.square_off_buffer_minutes} minute(s) of square-off ({self._config.square_off_time})",
            )
        return RuleResult(allowed=True)
