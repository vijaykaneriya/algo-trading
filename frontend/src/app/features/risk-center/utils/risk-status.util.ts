import type { StatusTone } from '@shared/components/status-indicator/status-indicator.component';
import type { RiskStatus } from '@features/decision-center/models/risk-evaluation.model';

const TONE_BY_STATUS: Record<RiskStatus, StatusTone> = {
  APPROVED: 'success',
  REJECTED: 'danger',
  WAIT: 'info',
};

export function toneForRiskStatus(status: RiskStatus): StatusTone {
  return TONE_BY_STATUS[status];
}
