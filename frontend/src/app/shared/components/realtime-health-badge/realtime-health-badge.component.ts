import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';

import { RealtimeService } from '@core/realtime/realtime.service';
import { toneForConnectionHealth } from '@core/realtime/realtime-tone.util';
import { BadgeComponent, type BadgeVariant } from '@shared/components/badge/badge.component';
import { humanizeEnum } from '@shared/utilities/string.utils';
import type { StatusTone } from '@shared/components/status-indicator/status-indicator.component';

const VARIANT_BY_TONE: Record<StatusTone, BadgeVariant> = {
  success: 'success',
  warning: 'warning',
  danger: 'danger',
  info: 'info',
  neutral: 'secondary',
};

/**
 * A compact badge reading `RealtimeService.connectionHealth()` — distinct
 * from `ConnectionStatusIndicatorComponent`, which shows the raw
 * `connectionState` (a lifecycle node like `'reconnecting'`). This shows
 * the coarser at-a-glance read (`healthy`/`degraded`/`unhealthy`/`unknown`)
 * a future system-health-style panel would want — the same `HealthCard`
 * shape the Dashboard (Frontend Step 4) already uses for other engines,
 * did this feature choose to add an eleventh tile there (it doesn't —
 * see this feature's README's Extension Points).
 */
@Component({
  selector: 'app-realtime-health-badge',
  standalone: true,
  imports: [BadgeComponent],
  templateUrl: './realtime-health-badge.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class RealtimeHealthBadgeComponent {
  private readonly realtime = inject(RealtimeService);

  protected readonly label = computed(() => humanizeEnum(this.realtime.connectionHealth()));
  protected readonly variant = computed(() => VARIANT_BY_TONE[toneForConnectionHealth(this.realtime.connectionHealth())]);
}
