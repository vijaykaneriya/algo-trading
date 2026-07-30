"""
domain/interfaces/risk_rule.py

RiskRule — the Strategy pattern applied to trade approval. RiskManager
depends only on this abstraction; adding an 11th rule later means writing
one new class and registering it — RiskManager's evaluation loop never
changes (Open/Closed).

Why two optional lifecycle hooks beyond check()?
  check() must stay a pure, side-effect-free predicate — evaluating it
  for a request that ultimately gets rejected by some OTHER, later rule
  must never corrupt a rule's own state. But two of the ten required
  rules are fundamentally about *history* that check() cannot observe on
  its own:
    - CooldownRule needs to know a trade LOST, which only happens later
      when a position closes — long after check() ran at entry time.
    - DailyTradeLimitRule must only count trades that were actually
      approved (by every rule, not just this one), which a single rule's
      check() can't know in isolation.
  RiskManager calls on_trade_opened() once, only after every rule has
  approved a request, and calls on_trade_closed() whenever a caller
  reports a trade outcome (see RiskManager.record_trade_closed). Stateless
  rules simply inherit the no-op defaults and never override either.
"""

from abc import ABC, abstractmethod
from datetime import datetime

from src.domain.entities.risk import RiskContext, RuleResult, TradeRequest


class RiskRule(ABC):
    """One independent, configurable risk check."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Unique rule name (e.g. 'Maximum Daily Loss') — surfaced directly in RiskDecision.rule."""
        raise NotImplementedError

    @abstractmethod
    def check(self, request: TradeRequest, context: RiskContext) -> RuleResult:
        """Pure evaluation — must not mutate the rule's own state (see class docstring)."""
        raise NotImplementedError

    def on_trade_opened(self, request: TradeRequest) -> None:
        """Called once, only for requests every rule approved. Default: no-op."""
        return None

    def on_trade_closed(self, symbol: str, net_pnl: float, closed_at: datetime) -> None:
        """Called when a caller reports a position closed, win or loss. Default: no-op."""
        return None
