/** `GET market/status` — raw WebSocket feed connection state (dev-testing endpoint, but the only source for this). */
export type MarketConnectionState = 'DISCONNECTED' | 'CONNECTING' | 'CONNECTED' | 'RECONNECTING' | 'STOPPING';

export interface MarketStatus {
  state: MarketConnectionState;
  subscriptions: Record<string, unknown>;
}

/**
 * `GET context/session` — richer session/trading-window read from the
 * Market Context Engine, distinct from orchestrator's own session_state.
 * Both fields are nullable — verified against the actual route
 * (`context.py#get_session`): it always returns the object, but with
 * `null`/`null` until `MarketContextEngine.get_current()` has a
 * snapshot (i.e. before its first `refresh()`), not just when the
 * engine hasn't been reached at all.
 */
export type MarketSession = 'PRE_OPEN' | 'OPENING' | 'MORNING' | 'MID_SESSION' | 'AFTERNOON' | 'CLOSING' | 'POST_MARKET';
export type TradingWindowStatus = 'ALLOWED' | 'CAUTION' | 'BLOCKED';

export interface TradingSessionInfo {
  session: MarketSession | null;
  trading_window: TradingWindowStatus | null;
}
