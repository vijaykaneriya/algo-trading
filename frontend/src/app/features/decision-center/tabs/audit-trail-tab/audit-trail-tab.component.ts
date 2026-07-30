import { ChangeDetectionStrategy, Component, booleanAttribute, input } from '@angular/core';

import { SkeletonLoaderComponent } from '@shared/components/skeleton-loader/skeleton-loader.component';
import { RelativeTimePipe } from '@shared/pipes/relative-time.pipe';
import type { AuditLogEntry } from '@features/dashboard/models/audit-log.model';

/**
 * `GET audit/logs?entity_type=Decision` — a genuinely correct, working,
 * decision-scoped call. Grepping every `PersistenceService`/audit
 * call site confirms `DecisionEngine.evaluate()` never writes to the
 * audit service, so this is expected to return `[]` today — the copy
 * below explains that rather than showing a generic "nothing here yet".
 */
@Component({
  selector: 'app-audit-trail-tab',
  standalone: true,
  imports: [SkeletonLoaderComponent, RelativeTimePipe],
  templateUrl: './audit-trail-tab.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class AuditTrailTabComponent {
  readonly entries = input<AuditLogEntry[]>([]);
  readonly loading = input(false, { transform: booleanAttribute });
}
