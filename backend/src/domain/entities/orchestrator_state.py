"""
domain/entities/orchestrator_state.py

OrchestratorState — the Trading Orchestrator's own lifecycle state
machine (Step 14). Distinct from every engine's business state
(TradeStatus, RiskStatus, DecisionStatus, ...) — this describes the
orchestrator itself: is it safe to route events, are monitors running,
is a REST caller allowed to call start()/pause()/stop() right now.

Deterministic transitions only — VALID_TRANSITIONS is the single source
of truth TradingOrchestrator checks before every state change, so an
invalid transition (e.g. STOPPED -> PAUSED) raises rather than silently
happening.
"""

from enum import Enum


class OrchestratorState(str, Enum):
    INITIALIZING = "INITIALIZING"
    READY = "READY"
    STARTING = "STARTING"
    RUNNING = "RUNNING"
    PAUSED = "PAUSED"
    RECOVERING = "RECOVERING"
    STOPPING = "STOPPING"
    STOPPED = "STOPPED"
    FAILED = "FAILED"


VALID_TRANSITIONS: dict[OrchestratorState, frozenset[OrchestratorState]] = {
    OrchestratorState.INITIALIZING: frozenset({OrchestratorState.READY, OrchestratorState.FAILED}),
    OrchestratorState.READY: frozenset({OrchestratorState.STARTING, OrchestratorState.FAILED}),
    OrchestratorState.STARTING: frozenset(
        {OrchestratorState.RECOVERING, OrchestratorState.RUNNING, OrchestratorState.FAILED}
    ),
    # RECOVERING only ever happens mid-startup (see TradingOrchestrator._recover(),
    # called only from start()) — success continues the startup sequence at
    # STARTING (monitors/events are still pending), it never jumps straight
    # to RUNNING.
    OrchestratorState.RECOVERING: frozenset({OrchestratorState.STARTING, OrchestratorState.FAILED}),
    OrchestratorState.RUNNING: frozenset(
        {OrchestratorState.PAUSED, OrchestratorState.STOPPING, OrchestratorState.FAILED}
    ),
    OrchestratorState.PAUSED: frozenset(
        {OrchestratorState.RUNNING, OrchestratorState.STOPPING, OrchestratorState.FAILED}
    ),
    OrchestratorState.STOPPING: frozenset({OrchestratorState.STOPPED, OrchestratorState.FAILED}),
    OrchestratorState.STOPPED: frozenset({OrchestratorState.STARTING}),
    OrchestratorState.FAILED: frozenset({OrchestratorState.STARTING, OrchestratorState.STOPPED}),
}
