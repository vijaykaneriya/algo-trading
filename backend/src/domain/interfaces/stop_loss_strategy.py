"""
domain/interfaces/stop_loss_strategy.py

StopLossStrategy — the Strategy Pattern applied to "how is a trade's
stop-loss price computed," per this step's explicit "Design using
Strategy Pattern" requirement.

Deliberately NOT wired into the existing per-tick evaluation in
services/trade_states.py (OpenTradeState/PartiallyExitedTradeState,
which already correctly combine fixed/breakeven/trailing and pick the
tightest — see _effective_stop_and_status) — that logic is untouched,
zero behavior change for every existing trade. These strategies are a
new, independent, directly callable capability: TradeManagementEngine
uses them for manual stop-loss recalculation (POST /trade/update-stoploss)
and can use them for recovery's initial-stop-loss seeding. A future step
wiring one of these INTO the per-tick path (e.g. to make the composite
choice itself configurable) is a natural next extension this interface
already supports, without needing to change again.

ATR-based is explicitly reserved (spec: "future extension") — no
ATRStopLossStrategy class exists; adding one later means one new class
implementing this same interface, nothing else changes.
"""

from abc import ABC, abstractmethod

from src.domain.entities.managed_trade import ManagedTrade


class StopLossStrategy(ABC):
    """Computes a stop-loss price for a trade, one specific way."""

    @property
    @abstractmethod
    def name(self) -> str:
        raise NotImplementedError

    @abstractmethod
    def calculate(self, trade: ManagedTrade) -> float:
        """Returns the stop-loss price this strategy would set for the trade right now."""
        raise NotImplementedError
