import { ChangeDetectionStrategy, Component, input } from '@angular/core';

import type { Order } from '@features/order-center/models/order.model';
import type { BrokerModeStatus } from '@features/dashboard/models/broker.model';

/** Real: broker_order_id, broker mode. Honest-unavailable: Exchange Order ID, raw API Response, distinct Acknowledgement Time, Broker Metadata — confirmed absent anywhere in the domain model. */
@Component({
  selector: 'app-broker-details-tab',
  standalone: true,
  templateUrl: './broker-details-tab.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class BrokerDetailsTabComponent {
  readonly order = input.required<Order>();
  readonly brokerMode = input<BrokerModeStatus | null>(null);
}
