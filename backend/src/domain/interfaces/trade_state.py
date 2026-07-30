"""
domain/interfaces/trade_state.py

TradeState — the State Pattern applied to trade lifecycle management.
Only two states have real rules to evaluate against an incoming price:
OPEN (the full rule set — target, break-even, partial exit, trailing
stop) and PARTIALLY_EXITED (the same rules, minus re-triggering a second
partial exit, operating on the reduced remaining_quantity). Every other
TradeStatus value is terminal — nothing left to evaluate, so no state
class exists for them.

A state's evaluate() never touches IBroker and never mutates trade.status
itself — it returns a TradeDecision describing what should happen, and
TradeManagementEngine is the only place that acts on it (calling
broker.close_position() for exits, or applying the status/price/breakeven
updates locally for MOVE_STOP_TO_BREAKEVEN and PARTIAL_EXIT). That split
is what keeps state classes pure and unit-testable without a broker.

evaluate() takes no config parameter, deliberately — that would make this
domain interface depend on TradeManagementConfig, which lives in the
service layer. Concrete state classes (services/trade_states.py) hold
their own config reference via constructor injection instead, the same
pattern RiskRule subclasses use for RiskManagerConfig.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum

from src.domain.entities.managed_trade import ManagedTrade
from src.domain.entities.trade_status import TradeStatus


class TradeAction(str, Enum):
    NONE = "NONE"
    MOVE_STOP_TO_BREAKEVEN = "MOVE_STOP_TO_BREAKEVEN"
    PARTIAL_EXIT = "PARTIAL_EXIT"
    FULL_EXIT = "FULL_EXIT"


@dataclass(frozen=True, slots=True)
class TradeDecision:
    action: TradeAction
    new_status: TradeStatus | None = None
    exit_quantity: int | None = None
    note: str = ""


class TradeState(ABC):
    """One TradeStatus's rules for what to do as a new price arrives."""

    @abstractmethod
    def evaluate(self, trade: ManagedTrade, price: float) -> TradeDecision:
        raise NotImplementedError
