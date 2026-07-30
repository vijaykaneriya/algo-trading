import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';

import { StatusIndicatorComponent } from '@shared/components/status-indicator/status-indicator.component';
import type { StatusTone } from '@shared/components/status-indicator/status-indicator.component';

/** `status.marketOpen`/`status.withinTradingHours` are both real, backend-computed booleans (`GET risk/status`). */
@Component({
  selector: 'app-market-status-badge',
  standalone: true,
  imports: [StatusIndicatorComponent],
  template: `<app-status-indicator [tone]="tone()" [label]="label()" />`,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class MarketStatusBadgeComponent {
  readonly marketOpen = input.required<boolean>();
  readonly withinTradingHours = input.required<boolean>();

  protected readonly label = computed(() => {
    if (this.marketOpen() && this.withinTradingHours()) return 'Market Open · Within Trading Hours';
    if (this.marketOpen()) return 'Market Open · Outside Trading Hours';
    return 'Market Closed';
  });

  protected readonly tone = computed<StatusTone>(() => {
    if (this.marketOpen() && this.withinTradingHours()) return 'success';
    if (this.marketOpen()) return 'warning';
    return 'neutral';
  });
}
