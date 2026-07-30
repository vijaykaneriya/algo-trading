import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';

import { RelativeTimePipe } from '@shared/pipes/relative-time.pipe';
import type { Order } from '@features/order-center/models/order.model';
import type { OrderEnrichment } from '@features/order-center/models/order-enrichment.model';

interface TimelinePoint {
  label: string;
  timestamp: Date;
  bestEffort: boolean;
}

/**
 * Composes `placed_at` (always real) with the 3 real enrichment
 * timestamps (best-effort matched) into one chronological list. Same
 * escalated-disclosure style as Decision Center's Timeline tab, since
 * this stacks a best-effort correlation on top of already-sparse data —
 * no fabricated intermediate events.
 */
@Component({
  selector: 'app-timeline-tab',
  standalone: true,
  imports: [RelativeTimePipe],
  templateUrl: './timeline-tab.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class TimelineTabComponent {
  readonly order = input.required<Order>();
  readonly enrichment = input.required<OrderEnrichment>();

  protected readonly points = computed<TimelinePoint[]>(() => {
    const points: TimelinePoint[] = [{ label: 'Placed', timestamp: this.order().placedAt, bestEffort: false }];
    const detail = this.enrichment().detail;
    if (detail?.submittedAt) points.push({ label: 'Submitted', timestamp: detail.submittedAt, bestEffort: true });
    if (detail?.acceptedAt) points.push({ label: 'Broker Acknowledged', timestamp: detail.acceptedAt, bestEffort: true });
    if (detail?.completedAt) points.push({ label: `Completed — ${detail.status}`, timestamp: detail.completedAt, bestEffort: true });
    return points.sort((a, b) => a.timestamp.getTime() - b.timestamp.getTime());
  });
}
