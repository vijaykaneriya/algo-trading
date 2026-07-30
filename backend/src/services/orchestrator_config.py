"""
services/orchestrator_config.py

OrchestratorConfig — every tunable the Trading Orchestrator reads, built
once from Settings in the DI layer, matching every other Config dataclass
in this codebase (RiskManagerConfig, ScannerConfiguration,
TradeManagementConfig, ...).

Deliberately does NOT duplicate any per-monitor interval
(instrument/scanner/context/order/trade monitors already read their own
poll interval from their own Settings fields) — this config only holds
orchestration-level tunables: whether to auto-start at all, whether to
auto-recover, how long shutdown/health/reconnect waits are allowed to
take, and the opt-in auto-routing flag.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class OrchestratorConfig:
    auto_start: bool                       # start the orchestrator from app.py's lifespan at process boot
    auto_recovery: bool                    # call RecoveryService.recover() during the startup sequence
    shutdown_timeout_seconds: float        # max time to wait for in-flight work before forcing shutdown
    health_check_interval_seconds: float
    reconnect_interval_seconds: float      # delay between broker/market-data reconnect attempts
    max_retry_count: int                   # reconnect attempts before a failure is treated as fatal
    session_poll_interval_seconds: float   # how often to re-derive TradingSessionState from MarketContextEngine
    auto_route_decisions: bool             # opt-in: DECISION_APPROVED -> RiskManager.validate() -> OrderExecutionEngine.execute()
    default_order_quantity: int            # position size used only when auto-routing and DecisionResult carries none
    default_stop_loss_percent: float       # TradeRequest.stop_loss_percent is a required float everywhere else in this codebase — used only when auto-routing, not a sizing/risk algorithm
    # Opt-in: Market Data -> Candle Builder -> Indicator -> Signal -> Decision
    # wiring (see services/live_signal_router.py, services/decision_monitor.py).
    # Off by default — enabling this means live ticks (once something has
    # called POST /market/subscribe) start producing real Signal/Decision
    # evaluations automatically, not just via manual REST calls.
    auto_wire_market_data: bool
    live_signal_timeframe: str             # e.g. "5m" — must be a value both Timeframe and CandleInterval support
    live_signal_ema_fast_period: int
    live_signal_ema_slow_period: int
    live_signal_rsi_period: int
    live_signal_max_candle_history: int
