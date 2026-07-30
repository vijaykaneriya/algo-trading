import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';

import { BadgeComponent, type BadgeVariant } from '@shared/components/badge/badge.component';
import { InfoIconComponent } from '@shared/components/info-icon/info-icon.component';
import type { StatusTone } from '@shared/components/status-indicator/status-indicator.component';

const VARIANT_BY_TONE: Record<StatusTone, BadgeVariant> = {
  success: 'success',
  warning: 'warning',
  danger: 'danger',
  info: 'info',
  neutral: 'secondary',
};

/**
 * One compact row in the System Health grid (SystemHealthComponent) —
 * an icon, a label, and a status badge. Deliberately smaller/denser
 * than StatusCardComponent (which is a standalone top-row tile); this
 * one is meant to sit tens-at-a-time inside a single shared card.
 */
@Component({
  selector: 'app-health-card',
  standalone: true,
  imports: [BadgeComponent, InfoIconComponent],
  templateUrl: './health-card.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class HealthCardComponent {
  readonly icon = input('bi-hdd-network');
  readonly label = input.required<string>();
  readonly statusLabel = input.required<string>();
  readonly tone = input<StatusTone>('neutral');
  readonly infoText = input<string>();

  protected readonly badgeVariant = computed(() => VARIANT_BY_TONE[this.tone()]);
}
