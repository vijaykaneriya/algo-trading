"""
services/target_strategies.py

Concrete TargetStrategy implementations.

SingleTargetStrategy is the default every trade uses unless explicitly
registered with a different one — it reproduces the exact pre-existing
behavior (one target, at initial_target_percent above entry, 100% exit)
byte-for-byte, so this step changes nothing for any trade that doesn't
opt into a different strategy.
"""

from datetime import datetime, timezone

from src.domain.entities.managed_trade import ManagedTrade
from src.domain.interfaces.target_strategy import TargetStrategy
from src.services.trade_management_config import TradeManagementConfig


class SingleTargetStrategy(TargetStrategy):
    """One target at initial_target_percent above entry — the pre-existing, default behavior."""

    def __init__(self, config: TradeManagementConfig) -> None:
        self._config = config

    @property
    def name(self) -> str:
        return "SINGLE"

    def targets(self, trade: ManagedTrade) -> list[float]:
        return [trade.entry_price * (1 + self._config.initial_target_percent / 100)]

    def exit_percent_for_rung(self, rung_index: int, total_rungs: int) -> float:
        return 100.0


class MultipleTargetStrategy(TargetStrategy):
    """A ladder of targets (up to 3), each booking a configured % of the original quantity."""

    def __init__(self, config: TradeManagementConfig) -> None:
        self._config = config

    @property
    def name(self) -> str:
        return "MULTIPLE"

    def targets(self, trade: ManagedTrade) -> list[float]:
        return [trade.entry_price * (1 + pct / 100) for pct in self._config.multi_target_percents]

    def exit_percent_for_rung(self, rung_index: int, total_rungs: int) -> float:
        percents = self._config.multi_target_exit_percents
        if rung_index < len(percents):
            return percents[rung_index]
        return 100.0 / total_rungs


class RiskRewardTargetStrategy(TargetStrategy):
    """Target = entry + (entry - stop_loss) * risk_reward_ratio — reward sized off the trade's own initial risk."""

    def __init__(self, config: TradeManagementConfig) -> None:
        self._config = config

    @property
    def name(self) -> str:
        return "RISK_REWARD"

    def targets(self, trade: ManagedTrade) -> list[float]:
        risk_per_unit = trade.entry_price - trade.stop_loss_price
        if risk_per_unit <= 0:
            return [trade.entry_price * (1 + self._config.initial_target_percent / 100)]
        return [trade.entry_price + risk_per_unit * self._config.risk_reward_ratio]

    def exit_percent_for_rung(self, rung_index: int, total_rungs: int) -> float:
        return 100.0


class PercentageTargetStrategy(TargetStrategy):
    """Target = entry * (1 + explicit percent) — same shape as SingleTargetStrategy but with its own, independently-settable percent."""

    def __init__(self, config: TradeManagementConfig, percent: float) -> None:
        self._config = config
        self._percent = percent

    @property
    def name(self) -> str:
        return "PERCENTAGE"

    def targets(self, trade: ManagedTrade) -> list[float]:
        return [trade.entry_price * (1 + self._percent / 100)]

    def exit_percent_for_rung(self, rung_index: int, total_rungs: int) -> float:
        return 100.0


class TimeBasedTargetStrategy(TargetStrategy):
    """
    Target tightens the longer a trade has been open: starts at
    initial_target_percent, linearly decays toward
    time_based_target_min_percent as entry_time approaches
    max_trade_duration_minutes — encouraging an earlier exit on a trade
    that's taking too long to move, rather than holding out for the full
    initial target indefinitely. Falls back to a flat target (no decay)
    when max_trade_duration_minutes is unset (0 = unlimited).
    """

    def __init__(self, config: TradeManagementConfig) -> None:
        self._config = config

    @property
    def name(self) -> str:
        return "TIME_BASED"

    def targets(self, trade: ManagedTrade) -> list[float]:
        if self._config.max_trade_duration_minutes <= 0:
            return [trade.entry_price * (1 + self._config.initial_target_percent / 100)]

        elapsed_minutes = (datetime.now(timezone.utc) - trade.entry_time).total_seconds() / 60
        fraction_elapsed = max(0.0, min(1.0, elapsed_minutes / self._config.max_trade_duration_minutes))
        percent = self._config.initial_target_percent - fraction_elapsed * (
            self._config.initial_target_percent - self._config.time_based_target_min_percent
        )
        return [trade.entry_price * (1 + max(percent, self._config.time_based_target_min_percent) / 100)]

    def exit_percent_for_rung(self, rung_index: int, total_rungs: int) -> float:
        return 100.0


# PercentageTargetStrategy is deliberately excluded — it takes an extra
# `percent` constructor argument the others don't, so it doesn't fit this
# uniform Strategy(config) lookup; construct it directly when needed.
TARGET_STRATEGIES: dict[str, type[TargetStrategy]] = {
    "SINGLE": SingleTargetStrategy,
    "MULTIPLE": MultipleTargetStrategy,
    "RISK_REWARD": RiskRewardTargetStrategy,
    "TIME_BASED": TimeBasedTargetStrategy,
}
