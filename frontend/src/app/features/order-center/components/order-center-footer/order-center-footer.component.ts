import { ChangeDetectionStrategy, Component, input } from '@angular/core';

import { RelativeTimePipe } from '@shared/pipes/relative-time.pipe';
import type { BrokerModeStatus } from '@features/dashboard/models/broker.model';

/** No equivalent "current config" concept for orders — shows last-refreshed + broker mode + poll interval instead. */
@Component({
  selector: 'app-order-center-footer',
  standalone: true,
  imports: [RelativeTimePipe],
  templateUrl: './order-center-footer.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class OrderCenterFooterComponent {
  readonly lastRefreshedAt = input<Date | null>(null);
  readonly brokerMode = input<BrokerModeStatus | null>(null);
  readonly pollIntervalMs = input(10_000);
}
