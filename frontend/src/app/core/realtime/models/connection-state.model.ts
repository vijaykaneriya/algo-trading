/**
 * The realtime connection's lifecycle state — owned by `ConnectionManager`,
 * re-exported (not copied) by `RealtimeService`. `recovering` is distinct
 * from `connected`: the socket is open, but `SubscriptionManager` hasn't
 * finished resending every active subscription yet — a consumer that
 * cares whether its subscriptions are actually live again (not just "the
 * socket is open") should wait for `connected`, not `recovering`.
 * `failed` (exhausted every automatic retry) is distinct from `closed`
 * (a deliberate `disconnect()` call) — only `failed` implies a manual
 * `reconnect()` is needed to try again.
 */
export type ConnectionState =
  | 'disconnected'
  | 'connecting'
  | 'connected'
  | 'reconnecting'
  | 'recovering'
  | 'closing'
  | 'closed'
  | 'failed';

/**
 * A coarser, at-a-glance read of connection quality — `ConnectionStatusIndicator`/
 * `RealtimeHealthBadge` render this, not the raw `ConnectionState` (an
 * operator cares "is this still working", not the exact state-machine node).
 */
export type ConnectionHealth = 'healthy' | 'degraded' | 'unhealthy' | 'unknown';
