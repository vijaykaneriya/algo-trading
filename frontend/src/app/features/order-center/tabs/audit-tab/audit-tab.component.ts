import { ChangeDetectionStrategy, Component, booleanAttribute, input } from '@angular/core';

import { SkeletonLoaderComponent } from '@shared/components/skeleton-loader/skeleton-loader.component';
import { EmptyStateComponent } from '@shared/components/empty-state/empty-state.component';
import { RelativeTimePipe } from '@shared/pipes/relative-time.pipe';
import type { AuditLogEntry } from '@features/dashboard/models/audit-log.model';

/**
 * `GET audit/logs?entity_type=Order` — the richest audit tab of all
 * three `*-center` features: `record_order()` (called from both
 * `/execute` and `/cancel`) always writes `ORDER_PLACED`/`ORDER_REJECTED`,
 * and `log_order_modified()`/`log_order_cancelled()` separately add
 * `ORDER_MODIFIED`/`ORDER_CANCELLED` — a single cancel call can produce
 * two rows. `ORDER_MODIFIED` here means "the execution result changed
 * mid-flight," NOT a user-facing modify action — no such capability exists.
 */
@Component({
  selector: 'app-audit-tab',
  standalone: true,
  imports: [SkeletonLoaderComponent, EmptyStateComponent, RelativeTimePipe],
  templateUrl: './audit-tab.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class AuditTabComponent {
  readonly entries = input<AuditLogEntry[]>([]);
  readonly loading = input(false, { transform: booleanAttribute });
}
