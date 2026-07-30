import { ChangeDetectionStrategy, Component, input } from '@angular/core';

import { RelativeTimePipe } from '@shared/pipes/relative-time.pipe';
import { OrderStatusBadgeComponent } from '@features/order-center/components/order-status-badge/order-status-badge.component';
import type { Order } from '@features/order-center/models/order.model';

/** Core `/orders/history` fields — no extra call. The single Modify disclosure point lives here, not scattered as disabled buttons elsewhere. */
@Component({
  selector: 'app-overview-tab',
  standalone: true,
  imports: [OrderStatusBadgeComponent, RelativeTimePipe],
  templateUrl: './overview-tab.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class OverviewTabComponent {
  readonly order = input.required<Order>();
}
