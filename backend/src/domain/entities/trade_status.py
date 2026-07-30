"""
domain/entities/trade_status.py

TradeStatus — the full lifecycle state for a ManagedTrade, matching the
Trade Management Engine's spec exactly. This is the State Pattern's state
identity; domain/interfaces/trade_state.py defines the behavior attached
to the two states that actually have rules to evaluate (OPEN,
PARTIALLY_EXITED) — every other value is terminal.

Bug-fix pass: removed NEW/CANCELLED/REJECTED — verified (grep across the
whole codebase) that TradeManagementEngine never assigns any of them;
ManagedTrade is always constructed directly with status=OPEN in
_adopt_position, so a "pending, not yet OPEN" state was never a real
possibility here (unlike Order/Decision, which have their own separate
NEW/REJECTED-shaped lifecycles this doesn't need to duplicate). COMPLETED
is kept — it's a real (if rare) fallback default in
_exit_reason_to_status, not dead code.

Step 13 enhancement additions (TIME_EXIT onward) — all additive:
  - TIME_EXIT: max_trade_duration_minutes reached — previously folded
    into AUTO_SQUARE_OFF (which now means specifically "market-close
    auto square-off," matching the spec's own separate "Time Exit" vs
    "Auto Square Off" exit reasons).
  - TARGET_1_HIT/TARGET_2_HIT/TARGET_3_HIT: rungs of a multi-target
    ladder (see services/target_strategies.py) — a trade using the
    default SingleTargetStrategy never produces these; it still
    produces plain TARGET_HIT on its one and only target, exactly as
    before. TARGET_1_HIT/TARGET_2_HIT are deliberately NOT terminal
    (see is_active below) — hitting an intermediate rung books a
    partial exit and the trade stays open for the remaining rungs;
    only TARGET_3_HIT, the ladder's last rung by construction (a
    3-target ladder is this engine's supported maximum), is a true
    full exit.
  - BROKER_EXIT/SYSTEM_EXIT/EMERGENCY_EXIT: see ExitReason
    (domain/entities/position.py) for what each means.
  - ARCHIVED: a terminal trade that has been moved out of
    TradeManagementEngine's hot in-memory dict after being persisted —
    see TradeManagementEngine.archive_completed_trades(). is_terminal
    remains True for it (an archived trade was already terminal before
    archiving; archiving doesn't change what happened to it, just where
    it's tracked).
"""

from enum import Enum


class TradeStatus(str, Enum):
    OPEN = "OPEN"
    PARTIALLY_EXITED = "PARTIALLY_EXITED"
    TARGET_HIT = "TARGET_HIT"
    STOP_LOSS_HIT = "STOP_LOSS_HIT"
    BREAKEVEN_EXIT = "BREAKEVEN_EXIT"
    TRAILING_STOP_EXIT = "TRAILING_STOP_EXIT"
    MANUAL_EXIT = "MANUAL_EXIT"
    AUTO_SQUARE_OFF = "AUTO_SQUARE_OFF"
    COMPLETED = "COMPLETED"
    # Step 13 enhancement additions
    TIME_EXIT = "TIME_EXIT"
    TARGET_1_HIT = "TARGET_1_HIT"
    TARGET_2_HIT = "TARGET_2_HIT"
    TARGET_3_HIT = "TARGET_3_HIT"
    BROKER_EXIT = "BROKER_EXIT"
    SYSTEM_EXIT = "SYSTEM_EXIT"
    EMERGENCY_EXIT = "EMERGENCY_EXIT"
    ARCHIVED = "ARCHIVED"

    @property
    def is_active(self) -> bool:
        """Still open and eligible for monitoring."""
        return self in (
            TradeStatus.OPEN, TradeStatus.PARTIALLY_EXITED,
            TradeStatus.TARGET_1_HIT, TradeStatus.TARGET_2_HIT,  # intermediate ladder rungs — see module docstring
        )

    @property
    def is_terminal(self) -> bool:
        return not self.is_active
