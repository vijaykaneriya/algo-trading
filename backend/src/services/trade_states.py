"""
services/trade_states.py

OpenTradeState / PartiallyExitedTradeState — the State Pattern's concrete
behavior. Both implement the same rule set in the same priority order
(target > break-even > partial exit > trailing/fixed stop); the only
difference is PartiallyExitedTradeState never re-triggers a second
partial exit, since this engine supports exactly one partial booking per
trade (documented limitation — see ManagedTrade's docstring on why
partial exits are virtual/local-only in the first place).

Priority order matters: checking target before the stop keeps a trade
that gapped through both levels in the same tick classified by the more
informative outcome (you hit your target, not "incidentally" your stop).
"""

from src.domain.entities.managed_trade import ManagedTrade
from src.domain.entities.trade_status import TradeStatus
from src.domain.interfaces.trade_state import TradeAction, TradeDecision, TradeState
from src.services.trade_management_config import TradeManagementConfig


def _effective_stop_and_status(trade: ManagedTrade) -> tuple[float, TradeStatus]:
    """Resolves the tighter of breakeven/trailing/fixed stop and which exit status it implies."""
    candidates: list[tuple[float, TradeStatus]] = [(trade.stop_loss_price, TradeStatus.STOP_LOSS_HIT)]

    if trade.breakeven_triggered:
        candidates.append((trade.entry_price, TradeStatus.BREAKEVEN_EXIT))

    if trade.trailing_stop_percent > 0 and trade.highest_price_since_entry > trade.entry_price:
        trailing_price = trade.highest_price_since_entry * (1 - trade.trailing_stop_percent / 100)
        candidates.append((trailing_price, TradeStatus.TRAILING_STOP_EXIT))

    return max(candidates, key=lambda c: c[0])


class OpenTradeState(TradeState):
    """Full position, no partial booking taken yet."""

    def __init__(self, config: TradeManagementConfig) -> None:
        self._config = config

    def evaluate(self, trade: ManagedTrade, price: float) -> TradeDecision:
        trade.current_price = price
        trade.highest_price_since_entry = max(trade.highest_price_since_entry, price)

        if price >= trade.target_price:
            return TradeDecision(TradeAction.FULL_EXIT, TradeStatus.TARGET_HIT, trade.remaining_quantity, "Target reached")

        if (
            self._config.breakeven_trigger_percent > 0
            and not trade.breakeven_triggered
            and price >= trade.entry_price * (1 + self._config.breakeven_trigger_percent / 100)
        ):
            return TradeDecision(TradeAction.MOVE_STOP_TO_BREAKEVEN, note="Breakeven trigger reached")

        if (
            self._config.partial_exit_trigger_percent > 0
            and not trade.partial_exits
            and price >= trade.entry_price * (1 + self._config.partial_exit_trigger_percent / 100)
        ):
            qty = self._config.partial_exit_quantity or round(
                trade.original_quantity * self._config.partial_exit_percent / 100
            )
            if 0 < qty < trade.remaining_quantity:
                return TradeDecision(TradeAction.PARTIAL_EXIT, TradeStatus.PARTIALLY_EXITED, qty, "Partial profit booking")

        effective_stop, stop_status = _effective_stop_and_status(trade)
        if price <= effective_stop:
            return TradeDecision(TradeAction.FULL_EXIT, stop_status, trade.remaining_quantity, "Stop hit")

        return TradeDecision(TradeAction.NONE)


class PartiallyExitedTradeState(TradeState):
    """Reduced position after one partial booking — same rules, no second partial exit."""

    def __init__(self, config: TradeManagementConfig) -> None:
        self._config = config

    def evaluate(self, trade: ManagedTrade, price: float) -> TradeDecision:
        trade.current_price = price
        trade.highest_price_since_entry = max(trade.highest_price_since_entry, price)

        if price >= trade.target_price:
            return TradeDecision(TradeAction.FULL_EXIT, TradeStatus.TARGET_HIT, trade.remaining_quantity, "Target reached")

        if (
            self._config.breakeven_trigger_percent > 0
            and not trade.breakeven_triggered
            and price >= trade.entry_price * (1 + self._config.breakeven_trigger_percent / 100)
        ):
            return TradeDecision(TradeAction.MOVE_STOP_TO_BREAKEVEN, note="Breakeven trigger reached")

        effective_stop, stop_status = _effective_stop_and_status(trade)
        if price <= effective_stop:
            return TradeDecision(TradeAction.FULL_EXIT, stop_status, trade.remaining_quantity, "Stop hit")

        return TradeDecision(TradeAction.NONE)
