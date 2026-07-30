import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';

import { BadgeComponent, type BadgeVariant } from '@shared/components/badge/badge.component';
import type { StatusTone } from '@shared/components/status-indicator/status-indicator.component';
import { toneForBuilderStatus } from '@features/strategy-builder/utils/builder-status.util';

const VARIANT_BY_TONE: Record<StatusTone, BadgeVariant> = {
  success: 'success',
  warning: 'warning',
  danger: 'danger',
  info: 'info',
  neutral: 'secondary',
};

/**
 * The one place a raw builder status is rendered — reused by the
 * strategy list and the editor header. Takes `string`, not the strict
 * `BuilderStatus` union — see `toneForBuilderStatus()`'s docstring for
 * why (`Strategy.builderStatus`, the value every real caller passes in,
 * is deliberately loosely typed).
 */
@Component({
  selector: 'app-builder-status-badge',
  standalone: true,
  imports: [BadgeComponent],
  template: `<app-badge [variant]="variant()">{{ status() }}</app-badge>`,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class BuilderStatusBadgeComponent {
  readonly status = input.required<string>();

  protected readonly variant = computed(() => VARIANT_BY_TONE[toneForBuilderStatus(this.status())]);
}
