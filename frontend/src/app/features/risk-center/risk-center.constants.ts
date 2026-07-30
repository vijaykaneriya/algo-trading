/**
 * Every Risk Center tunable in one place — nothing below is inlined as a
 * magic number anywhere else in this feature.
 */

/** No `'risk'` WebSocket broadcast exists (see RiskCenterService docstring) — polling is the only "live-ish" mechanism. */
export const DEFAULT_POLL_INTERVAL_MS = 10_000;
export const MIN_POLL_INTERVAL_MS = 5_000;

/** Small — this is only used to derive "Overall Risk Level" from the most recent entries; using the full /risk/violations list would skew it toward rejections only. */
export const RISK_HISTORY_POLL_LIMIT = 5;

export const AUDIT_LOGS_FETCH_LIMIT = 50;

/** `/risk/violations` has no `limit` param — it always returns the entire, unbounded, never-trimmed list. Past this size, the Violations tab shows a disclosure banner rather than silently rendering an enormous table. */
export const VIOLATIONS_LARGE_RESULT_WARN_THRESHOLD = 200;

export const DEFAULT_PAGE_SIZE = 20;
export const PAGE_SIZE_OPTIONS = [10, 20, 50, 100] as const;
