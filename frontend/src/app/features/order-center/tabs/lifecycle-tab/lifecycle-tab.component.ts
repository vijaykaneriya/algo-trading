import { ChangeDetectionStrategy, Component, booleanAttribute, input } from '@angular/core';

import { SkeletonLoaderComponent } from '@shared/components/skeleton-loader/skeleton-loader.component';
import { RelativeTimePipe } from '@shared/pipes/relative-time.pipe';
import type { Order } from '@features/order-center/models/order.model';
import type { OrderEnrichment } from '@features/order-center/models/order-enrichment.model';

/**
 * Renders exactly what's real: current `status` (always) + current
 * `phase` (only if enrichment matched) + the 3 real timestamps
 * (`submitted_at`/`accepted_at`/`completed_at`, only if enrichment
 * matched — `OrderModel` itself carries none of these). Explicitly
 * discloses that no discrete "Risk Approved"/"Broker Accepted"/
 * "Exchange Accepted"/"Queued" events exist anywhere in the backend —
 * `VALID_PHASE_TRANSITIONS` is enforced in code but never persisted
 * per-transition. Those rows render dimmed, never synthesized.
 */
@Component({
  selector: 'app-lifecycle-tab',
  standalone: true,
  imports: [SkeletonLoaderComponent, RelativeTimePipe],
  templateUrl: './lifecycle-tab.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class LifecycleTabComponent {
  readonly order = input.required<Order>();
  readonly enrichment = input.required<OrderEnrichment>();
  readonly enrichmentLoading = input(false, { transform: booleanAttribute });
}
