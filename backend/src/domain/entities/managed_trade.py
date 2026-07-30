"""
domain/entities/managed_trade.py

ManagedTrade — the Trade Management Engine's own record for one
position's full lifecycle, layered ON TOP OF whatever IBroker reports.

Why a separate entity from domain/entities/trade.py's Trade?
  Trade is a broker's flat record of one already-completed round-trip —
  that's all PaperBroker/DhanBroker need, and neither can be modified in
  this step. ManagedTrade is richer and mutable: it tracks state through
  its whole life (NEW -> OPEN -> ... -> a terminal status), partial
  exits, and break-even — none of which the broker layer knows about.
  A completed ManagedTrade (terminal status) doubles as the trade
  journal entry; there's no separate journal type.

IMPORTANT LIMITATION — read before touching partial exits:
  Neither PaperBroker nor DhanBroker (both off-limits this step) support
  closing PART of a position — their place_order/close_position always
  act on the whole thing. So a "partial exit" here is tracked ONLY at
  this layer: remaining_quantity drops, a PartialExit record is appended,
  and its P&L is realized in this engine's own bookkeeping — but the
  broker's live position size is untouched until the final full exit.
  This is a deliberate, honestly-documented consequence of not being
  allowed to extend the broker layer; true partial order execution would
  require IBroker to grow a partial-close method.

Step 13 enhancement additions, both additive with backward-compatible
defaults:
  - PartialExit.reason: labels WHICH mechanism triggered this booking
    (e.g. "TARGET_1_HIT" for a multi-target ladder rung) — empty string
    for the pre-existing single-partial-exit-trigger mechanism, unchanged.
  - ManagedTrade.target_index: which rung of a multi-target ladder this
    trade is currently watching (see services/target_strategies.py) —
    always 0 and unused for the default SingleTargetStrategy, exactly
    matching every trade's behavior before this step.
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta

from src.domain.entities.position import OptionType
from src.domain.entities.trade_status import TradeStatus


@dataclass(frozen=True, slots=True)
class PartialExit:
    """One virtual partial-profit booking — see module docstring's limitation note."""

    quantity: int
    price: float
    timestamp: datetime
    pnl: float
    reason: str = ""


@dataclass(slots=True)
class ManagedTrade:
    """One position's full managed lifecycle. Mutated in place while active."""

    trade_id: str
    symbol: str
    strategy_name: str
    option_type: OptionType | None
    status: TradeStatus
    original_quantity: int
    remaining_quantity: int
    entry_price: float
    average_price: float
    current_price: float
    stop_loss_price: float
    target_price: float
    trailing_stop_percent: float
    highest_price_since_entry: float
    breakeven_triggered: bool
    entry_time: datetime
    exit_time: datetime | None = None
    partial_exits: list[PartialExit] = field(default_factory=list)
    realized_pnl: float = 0.0
    target_index: int = 0

    @property
    def unrealized_pnl(self) -> float:
        return (self.current_price - self.entry_price) * self.remaining_quantity

    @property
    def total_pnl(self) -> float:
        return self.realized_pnl + self.unrealized_pnl

    @property
    def duration(self) -> timedelta:
        end = self.exit_time or datetime.now(self.entry_time.tzinfo)
        return end - self.entry_time

    @property
    def open_risk(self) -> float:
        """Potential further loss if the current stop is hit from here — 0 once flat or in profit-locked (breakeven) territory with no downside left."""
        return max(0.0, (self.current_price - self.stop_loss_price) * self.remaining_quantity)
