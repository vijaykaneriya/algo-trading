import type { StatusTone } from '@shared/components/status-indicator/status-indicator.component';
import type { OrchestratorState } from '@features/dashboard/models/orchestrator.model';
import type { MarketConnectionState } from '@features/dashboard/models/market-status.model';

/**
 * The dashboard's own status vocabulary (per the spec) — every backend
 * enum this feature reads (OrchestratorState, MarketConnectionState,
 * plain booleans) gets mapped down to one of these ten labels before it
 * ever reaches a template, so every status card/badge in the dashboard
 * speaks one consistent language regardless of which backend concept
 * it's describing.
 */
export type DashboardStatusLabel =
  | 'Healthy'
  | 'Warning'
  | 'Critical'
  | 'Offline'
  | 'Connecting'
  | 'Reconnecting'
  | 'Disconnected'
  | 'Running'
  | 'Paused'
  | 'Stopped'
  | 'Unknown';

const TONE_BY_LABEL: Record<DashboardStatusLabel, StatusTone> = {
  Healthy: 'success',
  Running: 'success',
  Connecting: 'info',
  Warning: 'warning',
  Reconnecting: 'warning',
  Paused: 'warning',
  Critical: 'danger',
  Offline: 'danger',
  Disconnected: 'danger',
  Stopped: 'neutral',
  Unknown: 'neutral',
};

export function toneForStatus(label: DashboardStatusLabel): StatusTone {
  return TONE_BY_LABEL[label];
}

/** For a plain `healthy: boolean` / `xxx_connected: boolean | null` field — null means "not reported", not "unhealthy". */
export function toneForBoolean(healthy: boolean | null | undefined): StatusTone {
  if (healthy === null || healthy === undefined) {
    return 'neutral';
  }
  return healthy ? 'success' : 'danger';
}

export function labelForBoolean(healthy: boolean | null | undefined, trueLabel: DashboardStatusLabel, falseLabel: DashboardStatusLabel): DashboardStatusLabel {
  if (healthy === null || healthy === undefined) {
    return 'Unknown';
  }
  return healthy ? trueLabel : falseLabel;
}

export function orchestratorStateLabel(state: OrchestratorState): DashboardStatusLabel {
  switch (state) {
    case 'RUNNING':
      return 'Running';
    case 'PAUSED':
      return 'Paused';
    case 'STARTING':
    case 'RECOVERING':
    case 'INITIALIZING':
      return 'Connecting';
    case 'STOPPING':
    case 'STOPPED':
      return 'Stopped';
    case 'READY':
      return 'Stopped';
    case 'FAILED':
      return 'Critical';
    default:
      return 'Unknown';
  }
}

export function marketConnectionLabel(state: MarketConnectionState): DashboardStatusLabel {
  switch (state) {
    case 'CONNECTED':
      return 'Healthy';
    case 'CONNECTING':
      return 'Connecting';
    // Distinct from CONNECTING — the feed connected at least once and then
    // dropped, and is now retrying with backoff. Collapsing this into
    // "Connecting" hid a failing retry loop behind what looked like a
    // single still-in-progress first attempt.
    case 'RECONNECTING':
      return 'Reconnecting';
    case 'DISCONNECTED':
      return 'Disconnected';
    case 'STOPPING':
      return 'Stopped';
    default:
      return 'Unknown';
  }
}
