/**
 * Every Decision Center tunable in one place — nothing below is inlined
 * as a magic number anywhere else in this feature.
 */

/** No `'decision'` WebSocket category exists (see DecisionService docstring) — polling is the only "live-ish" mechanism, same role DEFAULT_REFRESH_INTERVAL_MS plays in MarketWatchService. */
export const DEFAULT_POLL_INTERVAL_MS = 10_000;
export const MIN_POLL_INTERVAL_MS = 5_000;

/** Matches the backend's own `history_max_size` cap (`DecisionConfigResponse.history_max_size`) — asking for more than the backend ever keeps is pointless. */
export const HISTORY_FETCH_LIMIT = 100;
export const RISK_HISTORY_FETCH_LIMIT = 100;
export const EXECUTION_HISTORY_FETCH_LIMIT = 100;
export const AUDIT_LOGS_FETCH_LIMIT = 50;

/**
 * Best-effort correlation windows (seconds) — see `decision-correlation.util.ts`.
 * Risk gets the tightest window since `RiskDecisionResponse` carries no
 * symbol/strategy field at all (time-only match, the weakest heuristic
 * available). Execution can afford to be looser since it has `symbol` to
 * match on too.
 */
export const RISK_CORRELATION_WINDOW_SECONDS = 10;
export const EXECUTION_CORRELATION_WINDOW_SECONDS = 30;

/** `/decision/history` has no offset/cursor param — pagination below is client-side only, over the already-fetched array. */
export const DEFAULT_PAGE_SIZE = 20;
export const PAGE_SIZE_OPTIONS = [10, 20, 50, 100] as const;
