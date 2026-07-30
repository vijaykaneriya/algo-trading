import type { StatusTone } from '@shared/components/status-indicator/status-indicator.component';
import type { StrategyHealth, StrategyStatus } from '@features/strategy/models/strategy.model';

/**
 * Maps the backend's StrategyStatus/StrategyHealth enums (already the
 * exact vocabulary this feature's UI presents — see strategy.model.ts)
 * to this codebase's shared StatusTone, matching the dashboard's own
 * status-tone.util.ts convention: no raw enum reaches a template
 * without going through a tone function first.
 */
const TONE_BY_STATUS: Record<StrategyStatus, StatusTone> = {
  RUNNING: 'success',
  PAUSED: 'warning',
  WAITING: 'info',
  INITIALIZING: 'info',
  DISABLED: 'neutral',
};

const TONE_BY_HEALTH: Record<StrategyHealth, StatusTone> = {
  HEALTHY: 'success',
  WARNING: 'warning',
  ERROR: 'danger',
  OFFLINE: 'neutral',
};

export function toneForStrategyStatus(status: StrategyStatus): StatusTone {
  return TONE_BY_STATUS[status];
}

export function toneForStrategyHealth(health: StrategyHealth): StatusTone {
  return TONE_BY_HEALTH[health];
}
