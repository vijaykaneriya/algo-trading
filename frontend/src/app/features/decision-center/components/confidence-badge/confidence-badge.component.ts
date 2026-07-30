import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';

import { BadgeComponent, type BadgeVariant } from '@shared/components/badge/badge.component';
import { PercentageFormatPipe } from '@shared/pipes/percentage-format.pipe';
import type { StatusTone } from '@shared/components/status-indicator/status-indicator.component';
import { toneForConfidenceScore } from '@features/decision-center/utils/decision-status.util';

const VARIANT_BY_TONE: Record<StatusTone, BadgeVariant> = {
  success: 'success',
  warning: 'warning',
  danger: 'danger',
  info: 'info',
  neutral: 'secondary',
};

/** `confidence_score` is a real, plain 0..100 float from `DecisionResultResponse` (`ConfidenceScorer.score()` multiplies by 100 before returning it) — the tone bands are a presentation-only convenience, not a backend concept. */
@Component({
  selector: 'app-confidence-badge',
  standalone: true,
  imports: [BadgeComponent, PercentageFormatPipe],
  template: `<app-badge [variant]="variant()">{{ score() | percentageFormat: 0 }}</app-badge>`,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ConfidenceBadgeComponent {
  readonly score = input.required<number>();

  protected readonly variant = computed(() => VARIANT_BY_TONE[toneForConfidenceScore(this.score())]);
}
