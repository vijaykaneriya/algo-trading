import { ChangeDetectionStrategy, Component, booleanAttribute, input } from '@angular/core';

import { SkeletonLoaderComponent } from '@shared/components/skeleton-loader/skeleton-loader.component';
import { EmptyStateComponent } from '@shared/components/empty-state/empty-state.component';
import { RelativeTimePipe } from '@shared/pipes/relative-time.pipe';
import type { AuditLogEntry } from '@features/dashboard/models/audit-log.model';

/**
 * `GET audit/logs?entity_type=RiskEvent` — unlike Decision Center's
 * Audit tab (real call, confirmed always empty), this one is genuinely
 * populated: `PersistenceService.record_risk_event()` writes a real row
 * on every `POST /risk/validate` call, plus an audit-log row on every
 * rejection. This is the one view in this feature backed by durable
 * storage — it survives a backend restart, unlike every other number here.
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
