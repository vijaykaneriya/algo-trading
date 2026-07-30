"""
services/stop_loss_strategies.py

Concrete StopLossStrategy implementations. Each reproduces exactly one
of the sub-calculations already used inline in
services/trade_states.py::_effective_stop_and_status — extracted into
independently testable, independently swappable classes per this step's
"Design using Strategy Pattern" requirement, without changing that
function's existing combined (tightest-of-all) behavior.
"""

from src.domain.entities.managed_trade import ManagedTrade
from src.domain.interfaces.stop_loss_strategy import StopLossStrategy
from src.services.trade_management_config import TradeManagementConfig


class FixedStopLossStrategy(StopLossStrategy):
    """A stop price fixed at entry time, at a configured % below entry — never moves."""

    def __init__(self, config: TradeManagementConfig) -> None:
        self._config = config

    @property
    def name(self) -> str:
        return "FIXED"

    def calculate(self, trade: ManagedTrade) -> float:
        return trade.entry_price * (1 - self._config.initial_stop_loss_percent / 100)


class TrailingStopLossStrategy(StopLossStrategy):
    """Trails the highest price seen since entry, at a configured % below it — never moves down."""

    def __init__(self, config: TradeManagementConfig) -> None:
        self._config = config

    @property
    def name(self) -> str:
        return "TRAILING"

    def calculate(self, trade: ManagedTrade) -> float:
        if trade.trailing_stop_percent <= 0 or trade.highest_price_since_entry <= trade.entry_price:
            return trade.entry_price * (1 - self._config.initial_stop_loss_percent / 100)
        return trade.highest_price_since_entry * (1 - trade.trailing_stop_percent / 100)


class BreakevenStopLossStrategy(StopLossStrategy):
    """Stop pinned at entry price — for a trade an operator has decided should risk nothing further."""

    def __init__(self, config: TradeManagementConfig) -> None:
        self._config = config  # unused — kept for a uniform Strategy(config) construction signature

    @property
    def name(self) -> str:
        return "BREAKEVEN"

    def calculate(self, trade: ManagedTrade) -> float:
        return trade.entry_price


STOP_LOSS_STRATEGIES: dict[str, type[StopLossStrategy]] = {
    "FIXED": FixedStopLossStrategy,
    "TRAILING": TrailingStopLossStrategy,
    "BREAKEVEN": BreakevenStopLossStrategy,
}
