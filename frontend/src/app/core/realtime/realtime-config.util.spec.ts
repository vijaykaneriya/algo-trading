import { buildSocketUrl, mergeRealtimeConfig } from '@core/realtime/realtime-config.util';
import { REALTIME_DEFAULT_CONFIG } from '@core/constants/realtime.constants';

describe('buildSocketUrl', () => {
  it('appends the access token as a query param when the base URL has none yet', () => {
    expect(buildSocketUrl('ws://localhost/ws', 'abc123')).toBe('ws://localhost/ws?token=abc123');
  });

  it('appends with & when the base URL already has query params', () => {
    expect(buildSocketUrl('ws://localhost/ws?env=prod', 'abc123')).toBe('ws://localhost/ws?env=prod&token=abc123');
  });

  it('URL-encodes the access token', () => {
    expect(buildSocketUrl('ws://localhost/ws', 'a b+c')).toBe('ws://localhost/ws?token=a%20b%2Bc');
  });
});

describe('mergeRealtimeConfig', () => {
  it('uses REALTIME_DEFAULT_CONFIG entirely when no overrides are given', () => {
    const config = mergeRealtimeConfig('ws://localhost/ws');
    expect(config.url).toBe('ws://localhost/ws');
    expect(config.reconnect).toEqual(REALTIME_DEFAULT_CONFIG.reconnect);
    expect(config.heartbeat).toEqual(REALTIME_DEFAULT_CONFIG.heartbeat);
    expect(config.connectionTimeoutMs).toBe(REALTIME_DEFAULT_CONFIG.connectionTimeoutMs);
    expect(config.debug).toBe(REALTIME_DEFAULT_CONFIG.debug);
  });

  it('a partial reconnect override replaces only the given fields, not the whole sub-object', () => {
    const config = mergeRealtimeConfig('ws://localhost/ws', { reconnect: { maxAttempts: 3 } });
    expect(config.reconnect).toEqual({ ...REALTIME_DEFAULT_CONFIG.reconnect, maxAttempts: 3 });
  });

  it('a partial heartbeat override replaces only the given fields, not the whole sub-object', () => {
    const config = mergeRealtimeConfig('ws://localhost/ws', { heartbeat: { intervalMs: 5000 } });
    expect(config.heartbeat).toEqual({ ...REALTIME_DEFAULT_CONFIG.heartbeat, intervalMs: 5000 });
  });

  it('top-level overrides (debug, connectionTimeoutMs) replace the default value', () => {
    const config = mergeRealtimeConfig('ws://localhost/ws', { debug: true, connectionTimeoutMs: 2000 });
    expect(config.debug).toBe(true);
    expect(config.connectionTimeoutMs).toBe(2000);
  });
});
