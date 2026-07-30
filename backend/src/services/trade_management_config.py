"""
services/trade_management_config.py

TradeManagementConfig — every tunable the Trade Management Engine reads,
built once from Settings in the DI layer ("read all values from
configuration, do not hardcode").

initial_stop_loss_percent / initial_target_percent / initial_trailing_stop_percent
are NOT redundant with what PaperBroker/DhanBroker already compute at
order-open time — they're the fallback used when TradeManagementEngine
*discovers* a broker position with no meaningful stop/target of its own.
That happens in exactly one important case: recovery after a restart.
DhanBroker's per-position metadata (target/stop-loss/trailing) lives in
its own in-memory _local_meta, which a process restart wipes just like
everything else in this codebase — but the REAL position on Dhan's
servers survives. When TradeManagementEngine reconciles and finds that
position again, DhanBroker reports it with stop_loss_price=0.0 (no local
metadata to draw from), and these config values are what let recovery
re-establish a sane stop/target instead of leaving the position
unmanaged.

Step 13 enhancement additions (multi_target_percents onward) — all new
fields have defaults, appended after the original 11 required fields, so
every existing construction call site (api/dependencies/trade.py, which
this step updates anyway) keeps working unchanged in spirit even though
that one file is the only real caller.
"""

from dataclasses import dataclass, field
from datetime import time


@dataclass(frozen=True)
class TradeManagementConfig:
    initial_stop_loss_percent: float
    initial_target_percent: float
    initial_trailing_stop_percent: float
    breakeven_trigger_percent: float       # price move % from entry that moves stop to entry; 0 disables
    partial_exit_trigger_percent: float    # price move % from entry that triggers the partial booking
    partial_exit_percent: float            # % of original_quantity to book (used if partial_exit_quantity is 0)
    partial_exit_quantity: int             # absolute override; 0 means "use partial_exit_percent instead"
    market_close_exit_time: time           # IST — auto square-off at/after this time
    max_trade_duration_minutes: int        # 0 = unlimited
    sync_interval_seconds: float
    monitor_poll_interval_seconds: float

    # Step 13 enhancement additions
    multi_target_percents: tuple[float, ...] = (33.0, 66.0, 100.0)       # % above entry, per rung, ascending
    multi_target_exit_percents: tuple[float, ...] = (33.0, 33.0, 34.0)   # % of original_quantity booked per rung
    risk_reward_ratio: float = 2.0
    time_based_target_min_percent: float = 5.0
    mtm_update_interval_seconds: float = 5.0
    archive_after_seconds: float = 3600.0  # how long a terminal trade stays queryable via get_trade() before archive_completed_trades() removes it from the hot dict
