import type { RealtimeConfig } from '@core/realtime/models/realtime-config.model';

/**
 * Default realtime configuration — every field is overridable per the
 * spec's "Configuration" section (endpoint URL, reconnect interval,
 * heartbeat interval, timeout, maximum retries, debug logging all
 * configurable, no hardcoded values). `RealtimeService` merges its
 * caller-supplied partial config over this, not the other way round.
 */
export const REALTIME_DEFAULT_CONFIG: Omit<RealtimeConfig, 'url'> = {
  reconnect: {
    enabled: true,
    initialDelayMs: 1_000,
    maxDelayMs: 30_000,
    backoffMultiplier: 2,
    maxAttempts: 10,
  },
  heartbeat: {
    enabled: true,
    intervalMs: 15_000,
    timeoutMs: 45_000,
    pingMessage: { type: 'ping' },
  },
  connectionTimeoutMs: 10_000,
  debug: false,
} as const;

/** How many recent events EventRouter keeps in its `recentEvents` signal before dropping the oldest — a live feed, not an unbounded log (see PersistenceService/audit_logs on the backend for that). */
export const REALTIME_EVENT_HISTORY_SIZE = 100;
