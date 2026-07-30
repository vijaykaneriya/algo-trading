/**
 * Wire-format types for `GET orchestrator/status` and `GET
 * orchestrator/health` — field names and enum string values verified
 * against `backend/src/api/v1/schemas/orchestrator.py` and
 * `backend/src/domain/entities/orchestrator_state.py`/`trading_session.py`
 * directly (not assumed — see Step 15's `usernameOrEmail` vs
 * `username_or_email` incident for why that matters here).
 */
export type OrchestratorState =
  | 'INITIALIZING'
  | 'READY'
  | 'STARTING'
  | 'RUNNING'
  | 'PAUSED'
  | 'RECOVERING'
  | 'STOPPING'
  | 'STOPPED'
  | 'FAILED';

export type TradingSessionState =
  | 'PRE_MARKET'
  | 'MARKET_OPEN'
  | 'TRADING_ACTIVE'
  | 'STOP_NEW_ENTRIES'
  | 'AUTO_SQUARE_OFF'
  | 'MARKET_CLOSED'
  | 'SESSION_FINISHED';

export interface OrchestratorStatus {
  state: OrchestratorState;
  session_state: TradingSessionState | null;
  trading_enabled: boolean;
}

/** Keys are fixed by the backend's orchestrator monitor registry — see OrchestratorHealth model docstring in the service that consumes this. */
export interface OrchestratorMonitors {
  instrument: boolean;
  scanner: boolean;
  context: boolean;
  order: boolean;
  trade: boolean;
  decision: boolean;
}

export interface OrchestratorHealth {
  healthy: boolean;
  broker_connected: boolean | null;
  market_data_connected: boolean | null;
  database_healthy: boolean;
  monitors: OrchestratorMonitors;
  checked_at: string;
}
