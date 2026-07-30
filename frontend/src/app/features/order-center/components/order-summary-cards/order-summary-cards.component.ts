import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';

import { CardComponent } from '@shared/components/card/card.component';
import { RelativeTimePipe } from '@shared/pipes/relative-time.pipe';
import { OrderSummaryCardComponent } from '@features/order-center/components/order-summary-card/order-summary-card.component';
import type { Order } from '@features/order-center/models/order.model';
import type { BrokerModeStatus } from '@features/dashboard/models/broker.model';
import { ACCEPTED_STATUSES } from '@features/order-center/utils/order-status.util';

/**
 * All 14 cards the spec asks for, every one visible in the same grid.
 * 10 are real/real-derived counts and averages computed from the
 * currently-loaded `/orders/history` sample (bounded by
 * `ORDERS_FETCH_LIMIT`, resets on backend restart — same "sample, not
 * lifetime" honesty as Decision Center's/Risk Center's own cards);
 * Queued and Expired have no backing `OrderStatus` value at all and
 * render as honest `unavailable`, never a fabricated 0.
 */
@Component({
  selector: 'app-order-summary-cards',
  standalone: true,
  imports: [OrderSummaryCardComponent, CardComponent, RelativeTimePipe],
  templateUrl: './order-summary-cards.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class OrderSummaryCardsComponent {
  readonly orders = input.required<Order[]>();
  readonly avgExecutionTimeSeconds = input<number | null>(null);
  readonly avgFillTimeSeconds = input<number | null>(null);
  readonly brokerMode = input<BrokerModeStatus | null>(null);
  readonly lastRefreshedAt = input<Date | null>(null);

  protected readonly todaysOrdersCount = computed(() => {
    const startOfToday = new Date();
    startOfToday.setHours(0, 0, 0, 0);
    const startMs = startOfToday.getTime();
    return this.orders().filter((o) => o.placedAt.getTime() >= startMs).length;
  });

  protected readonly pendingCount = computed(() => this.countByStatus('PENDING'));
  protected readonly acceptedCount = computed(() => this.orders().filter((o) => ACCEPTED_STATUSES.has(o.status)).length);
  protected readonly submittedCount = computed(() => this.countByStatus('SUBMITTED'));
  protected readonly partiallyFilledCount = computed(() => this.countByStatus('PARTIALLY_FILLED'));
  protected readonly filledCount = computed(() => this.countByStatus('FILLED'));
  protected readonly cancelledCount = computed(() => this.countByStatus('CANCELLED'));
  protected readonly rejectedCount = computed(() => this.countByStatus('REJECTED'));

  private countByStatus(status: Order['status']): number {
    return this.orders().filter((o) => o.status === status).length;
  }
}
