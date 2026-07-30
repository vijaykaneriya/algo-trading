import { REALTIME_DEFAULT_CONFIG } from '@core/constants/realtime.constants';
import type { RealtimeConfig, RealtimeConfigOverrides } from '@core/realtime/models/realtime-config.model';

/** Appends the access token as a query param — a browser WebSocket can't set an Authorization header, so this is the seam. `encodeURIComponent` since a JWT can (rarely) contain characters not safe unencoded in a query string. */
export function buildSocketUrl(baseUrl: string, accessToken: string): string {
  const separator = baseUrl.includes('?') ? '&' : '?';
  return `${baseUrl}${separator}token=${encodeURIComponent(accessToken)}`;
}

/** Merges a caller-supplied partial config over REALTIME_DEFAULT_CONFIG — a partial `reconnect`/`heartbeat` override replaces only the fields given, not the whole sub-object. */
export function mergeRealtimeConfig(url: string, overrides?: RealtimeConfigOverrides): RealtimeConfig {
  return {
    url,
    debug: overrides?.debug ?? REALTIME_DEFAULT_CONFIG.debug,
    connectionTimeoutMs: overrides?.connectionTimeoutMs ?? REALTIME_DEFAULT_CONFIG.connectionTimeoutMs,
    reconnect: { ...REALTIME_DEFAULT_CONFIG.reconnect, ...overrides?.reconnect },
    heartbeat: { ...REALTIME_DEFAULT_CONFIG.heartbeat, ...overrides?.heartbeat },
  };
}
