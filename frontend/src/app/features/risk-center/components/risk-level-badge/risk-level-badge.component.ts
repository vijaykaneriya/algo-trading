import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';

import { BadgeComponent, type BadgeVariant } from '@shared/components/badge/badge.component';
import type { StatusTone } from '@shared/components/status-indicator/status-indicator.component';
import { riskLevelFromScore, toneForRiskLevel } from '@features/risk-center/utils/risk-level.util';

const VARIANT_BY_TONE: Record<StatusTone, BadgeVariant> = {
  success: 'success',
  warning: 'warning',
  danger: 'danger',
  info: 'info',
  neutral: 'secondary',
};

/** Bands an already-backend-computed `risk_score` (0..100, HIGH = safe) for legibility — see `risk-level.util.ts` for the verified, inverted direction. */
@Component({
  selector: 'app-risk-level-badge',
  standalone: true,
  imports: [BadgeComponent],
  template: `<app-badge [variant]="variant()">{{ level() }}</app-badge>`,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class RiskLevelBadgeComponent {
  readonly score = input.required<number>();

  protected readonly level = computed(() => riskLevelFromScore(this.score()));
  protected readonly variant = computed(() => VARIANT_BY_TONE[toneForRiskLevel(this.level())]);
}
