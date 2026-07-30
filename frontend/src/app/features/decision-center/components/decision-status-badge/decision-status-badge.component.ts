import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';

import { BadgeComponent, type BadgeVariant } from '@shared/components/badge/badge.component';
import type { StatusTone } from '@shared/components/status-indicator/status-indicator.component';
import type { DecisionStatus } from '@features/decision-center/models/decision.model';
import { toneForDecisionStatus } from '@features/decision-center/utils/decision-status.util';

const VARIANT_BY_TONE: Record<StatusTone, BadgeVariant> = {
  success: 'success',
  warning: 'warning',
  danger: 'danger',
  info: 'info',
  neutral: 'secondary',
};

/** The one place a raw DecisionStatus is rendered — reused by the table, summary cards, and detail dialog. */
@Component({
  selector: 'app-decision-status-badge',
  standalone: true,
  imports: [BadgeComponent],
  template: `<app-badge [variant]="variant()">{{ status() }}</app-badge>`,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class DecisionStatusBadgeComponent {
  readonly status = input.required<DecisionStatus>();

  protected readonly variant = computed(() => VARIANT_BY_TONE[toneForDecisionStatus(this.status())]);
}
