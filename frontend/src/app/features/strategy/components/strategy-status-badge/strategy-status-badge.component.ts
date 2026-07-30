import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';

import { BadgeComponent, type BadgeVariant } from '@shared/components/badge/badge.component';
import type { StatusTone } from '@shared/components/status-indicator/status-indicator.component';
import type { StrategyHealth, StrategyStatus } from '@features/strategy/models/strategy.model';
import { toneForStrategyHealth, toneForStrategyStatus } from '@features/strategy/utils/strategy-status.util';

const VARIANT_BY_TONE: Record<StatusTone, BadgeVariant> = {
  success: 'success',
  warning: 'warning',
  danger: 'danger',
  info: 'info',
  neutral: 'secondary',
};

/** Status + health as a pair of badges — the one place a raw StrategyStatus/StrategyHealth is rendered, reused by the table, cards, and detail panel. */
@Component({
  selector: 'app-strategy-status-badge',
  standalone: true,
  imports: [BadgeComponent],
  templateUrl: './strategy-status-badge.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class StrategyStatusBadgeComponent {
  readonly status = input.required<StrategyStatus>();
  readonly health = input.required<StrategyHealth>();
  readonly showHealth = input(true);

  protected readonly statusVariant = computed(() => VARIANT_BY_TONE[toneForStrategyStatus(this.status())]);
  protected readonly healthVariant = computed(() => VARIANT_BY_TONE[toneForStrategyHealth(this.health())]);
}
