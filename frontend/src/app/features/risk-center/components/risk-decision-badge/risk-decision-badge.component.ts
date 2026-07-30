import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';

import { BadgeComponent, type BadgeVariant } from '@shared/components/badge/badge.component';
import type { StatusTone } from '@shared/components/status-indicator/status-indicator.component';
import type { RiskStatus } from '@features/decision-center/models/risk-evaluation.model';
import { toneForRiskStatus } from '@features/risk-center/utils/risk-status.util';

const VARIANT_BY_TONE: Record<StatusTone, BadgeVariant> = {
  success: 'success',
  warning: 'warning',
  danger: 'danger',
  info: 'info',
  neutral: 'secondary',
};

/** The one place a raw RiskStatus is rendered — reused by the violations table and the detail dialog. */
@Component({
  selector: 'app-risk-decision-badge',
  standalone: true,
  imports: [BadgeComponent],
  template: `<app-badge [variant]="variant()">{{ status() }}</app-badge>`,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class RiskDecisionBadgeComponent {
  readonly status = input.required<RiskStatus>();

  protected readonly variant = computed(() => VARIANT_BY_TONE[toneForRiskStatus(this.status())]);
}
