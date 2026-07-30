/**
 * Everything about the realtime layer's behavior that shouldn't be a
 * hardcoded magic number — see `realtime.constants.ts` for the defaults
 * every field here falls back to. `RealtimeService` accepts a *partial*
 * override (e.g. a test passing a 5ms heartbeat interval) merged over
 * those defaults, so nothing needs to specify the whole shape just to
 * change one value.
 */
export interface ReconnectConfig {
  enabled: boolean;
  /** Delay before the first reconnect attempt. */
  initialDelayMs: number;
  /** Exponential backoff never waits longer than this between attempts. */
  maxDelayMs: number;
  /** Multiplier applied to the delay after each failed attempt. */
  backoffMultiplier: number;
  /** 0 means unlimited — reconnection never gives up on its own. */
  maxAttempts: number;
}

export interface HeartbeatConfig {
  enabled: boolean;
  intervalMs: number;
  /** No message of any kind received within this window ⇒ connection presumed dead, reconnect triggered. Deliberately NOT "no pong specifically" — see ConnectionManager's docstring on why the backend's exact heartbeat reply format isn't assumed. */
  timeoutMs: number;
  /** The literal object sent as a ping — configurable since the real backend's expected shape isn't known yet. */
  pingMessage: Record<string, unknown>;
}

export interface RealtimeConfig {
  /** Full WebSocket URL, including scheme (ws/wss) — from ConfigurationService.wsBaseUrl, never hardcoded. */
  url: string;
  reconnect: ReconnectConfig;
  heartbeat: HeartbeatConfig;
  /** How long a single connection ATTEMPT may take before it's treated as failed and reconnect logic takes over. */
  connectionTimeoutMs: number;
  debug: boolean;
}

/**
 * What a caller may hand `mergeRealtimeConfig()`/`RealtimeService.connect()`
 * — deliberately distinct from `Partial<RealtimeConfig>`, whose `reconnect`/
 * `heartbeat` fields would still need every sub-field specified once
 * present at all. `mergeRealtimeConfig()` genuinely deep-merges these two
 * sub-objects field-by-field, so a caller overriding just one heartbeat
 * value (e.g. a test using a 5ms interval) shouldn't need to restate the rest.
 */
export type RealtimeConfigOverrides = Partial<Omit<RealtimeConfig, 'reconnect' | 'heartbeat' | 'url'>> & {
  reconnect?: Partial<ReconnectConfig>;
  heartbeat?: Partial<HeartbeatConfig>;
};
