/**
 * Every Order Center tunable in one place — nothing below is inlined as
 * a magic number anywhere else in this feature.
 */

/** No `'order'`/`'broker'` WebSocket broadcast exists (see OrderCenterService docstring) — polling is the only "live-ish" mechanism. */
export const DEFAULT_POLL_INTERVAL_MS = 10_000;
export const MIN_POLL_INTERVAL_MS = 5_000;

/** Matches `GET /orders/history`'s own default `limit=100` — asking for more than the backend defaults to is pointless. */
export const ORDERS_FETCH_LIMIT = 100;

/** Bounded sample for the Average Execution/Fill Time cards, via `GET /execution/history?limit=` — deliberately NOT the unbounded `GET /execution/orders`, which is reserved for the one-shot, user-triggered enrichment lookup where completeness (not size) is the point. */
export const EXECUTION_SAMPLE_LIMIT = 50;

export const AUDIT_LOGS_FETCH_LIMIT = 50;

export const DEFAULT_PAGE_SIZE = 20;
export const PAGE_SIZE_OPTIONS = [10, 20, 50, 100] as const;
