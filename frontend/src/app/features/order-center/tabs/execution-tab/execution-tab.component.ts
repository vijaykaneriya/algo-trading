import { ChangeDetectionStrategy, Component, booleanAttribute, input, output } from '@angular/core';

import { ButtonComponent } from '@shared/components/button/button.component';
import { SkeletonLoaderComponent } from '@shared/components/skeleton-loader/skeleton-loader.component';
import { RelativeTimePipe } from '@shared/pipes/relative-time.pipe';
import { OrderStatusBadgeComponent } from '@features/order-center/components/order-status-badge/order-status-badge.component';
import type { OrderEnrichment } from '@features/order-center/models/order-enrichment.model';

/**
 * Full `ExecutionDetail` when `matchType === 'exact-broker-order-id'` —
 * an EXACT field match (`broker_order_id`), stronger than Decision
 * Center's fuzzy time-window correlation, but still disclosed as
 * best-effort since the source (`/execution/orders`) is in-memory-only
 * and may simply not have the row anymore.
 */
@Component({
  selector: 'app-execution-tab',
  standalone: true,
  imports: [ButtonComponent, SkeletonLoaderComponent, RelativeTimePipe, OrderStatusBadgeComponent],
  templateUrl: './execution-tab.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ExecutionTabComponent {
  readonly enrichment = input.required<OrderEnrichment>();
  readonly enrichmentLoading = input(false, { transform: booleanAttribute });

  readonly recheckClicked = output<void>();
}
