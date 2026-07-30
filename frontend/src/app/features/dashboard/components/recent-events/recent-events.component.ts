import { ChangeDetectionStrategy, Component, booleanAttribute, input, output } from '@angular/core';

import { CardComponent } from '@shared/components/card/card.component';
import { EmptyStateComponent } from '@shared/components/empty-state/empty-state.component';
import { ErrorStateComponent } from '@shared/components/error-state/error-state.component';
import { SkeletonLoaderComponent } from '@shared/components/skeleton-loader/skeleton-loader.component';
import { EventCardComponent } from '@features/dashboard/components/event-card/event-card.component';
import type { AuditLogEntry } from '@features/dashboard/models/audit-log.model';
import { toneForStatus, type DashboardStatusLabel } from '@features/dashboard/utils/status-tone.util';
import type { StatusTone } from '@shared/components/status-indicator/status-indicator.component';

/** Audit-log-backed "what just happened" feed (`GET audit/logs`) — the closest thing this backend has to a system event stream today. */
@Component({
  selector: 'app-recent-events',
  standalone: true,
  imports: [CardComponent, EmptyStateComponent, ErrorStateComponent, SkeletonLoaderComponent, EventCardComponent],
  templateUrl: './recent-events.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class RecentEventsComponent {
  readonly events = input<AuditLogEntry[]>([]);
  readonly loading = input(false, { transform: booleanAttribute });
  readonly failed = input(false, { transform: booleanAttribute });

  readonly retry = output<void>();

  protected trackByEventId(_index: number, event: AuditLogEntry): string {
    return event.id;
  }

  /** REJECTED/FAILED-flavored actions read as warnings/errors; everything else (PLACED, LOGIN, EXIT, ...) is neutral informational activity. */
  protected toneFor(action: string): StatusTone {
    const label: DashboardStatusLabel = /REJECT|FAIL|ERROR|VIOLATION/i.test(action) ? 'Warning' : 'Unknown';
    return toneForStatus(label);
  }
}
