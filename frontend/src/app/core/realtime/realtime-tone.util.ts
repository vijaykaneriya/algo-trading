import type { StatusTone } from '@shared/components/status-indicator/status-indicator.component';
import type { ConnectionHealth, ConnectionState } from '@core/realtime/models/connection-state.model';

const TONE_BY_STATE: Record<ConnectionState, StatusTone> = {
  disconnected: 'neutral',
  connecting: 'info',
  connected: 'success',
  reconnecting: 'warning',
  recovering: 'info',
  closing: 'neutral',
  closed: 'neutral',
  failed: 'danger',
};

const TONE_BY_HEALTH: Record<ConnectionHealth, StatusTone> = {
  healthy: 'success',
  degraded: 'warning',
  unhealthy: 'danger',
  unknown: 'neutral',
};

export function toneForConnectionState(state: ConnectionState): StatusTone {
  return TONE_BY_STATE[state];
}

export function toneForConnectionHealth(health: ConnectionHealth): StatusTone {
  return TONE_BY_HEALTH[health];
}
