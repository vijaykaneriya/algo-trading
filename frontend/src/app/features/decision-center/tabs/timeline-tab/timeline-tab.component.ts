import { ChangeDetectionStrategy, Component, booleanAttribute, input } from '@angular/core';

import { SkeletonLoaderComponent } from '@shared/components/skeleton-loader/skeleton-loader.component';
import { RelativeTimePipe } from '@shared/pipes/relative-time.pipe';
import type { TimelineEntry } from '@features/decision-center/models/decision-row.model';

const ICON_BY_KIND: Record<TimelineEntry['kind'], string> = {
  decision: 'bi-clipboard-check',
  risk: 'bi-shield-check',
  execution: 'bi-arrow-left-right',
};

/**
 * Merges the decision itself with its best-effort correlated risk/
 * execution matches into one chronological list. Escalated disclosure
 * versus the individual Risk/Execution tabs, since this composes two
 * independent best-effort matches — never present as an authoritative
 * decision audit trail.
 */
@Component({
  selector: 'app-timeline-tab',
  standalone: true,
  imports: [SkeletonLoaderComponent, RelativeTimePipe],
  templateUrl: './timeline-tab.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class TimelineTabComponent {
  readonly entries = input<TimelineEntry[]>([]);
  readonly loading = input(false, { transform: booleanAttribute });

  protected iconFor(kind: TimelineEntry['kind']): string {
    return ICON_BY_KIND[kind];
  }
}
