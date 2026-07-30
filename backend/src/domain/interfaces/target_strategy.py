"""
domain/interfaces/target_strategy.py

TargetStrategy — the Strategy Pattern applied to "how many targets does
this trade have, and at what prices," per this step's "Support Single
Target, Multiple Targets, Risk-Reward Based Target, Percentage Based
Target, Time Based Target... Future extensibility is important."

Before this step, a ManagedTrade had exactly one target_price and no
pluggable way to compute or extend it. SingleTargetStrategy reproduces
that exact behavior — the default, used unless a trade is explicitly
registered with a different one — so every existing trade's behavior is
byte-for-byte unchanged.

targets() returns the FULL ladder up front (one element for a single
target, up to three for MultipleTargetStrategy) rather than being asked
"what's next" one at a time — TradeManagementEngine advances through the
returned list itself via ManagedTrade.target_index, keeping this
interface a pure calculator with no memory of where any particular trade
currently stands.
"""

from abc import ABC, abstractmethod

from src.domain.entities.managed_trade import ManagedTrade


class TargetStrategy(ABC):
    """Computes the full target ladder for a trade, one specific way."""

    @property
    @abstractmethod
    def name(self) -> str:
        raise NotImplementedError

    @abstractmethod
    def targets(self, trade: ManagedTrade) -> list[float]:
        """Returns the ordered target price ladder (ascending), at least one element."""
        raise NotImplementedError

    @abstractmethod
    def exit_percent_for_rung(self, rung_index: int, total_rungs: int) -> float:
        """% of original_quantity to book when `rung_index` (0-based) is hit — the LAST rung always means 100% of whatever remains."""
        raise NotImplementedError
