import { ChangeDetectionStrategy, Component, booleanAttribute, input, output } from '@angular/core';

import { CardComponent } from '@shared/components/card/card.component';
import { EmptyStateComponent } from '@shared/components/empty-state/empty-state.component';
import { ErrorStateComponent } from '@shared/components/error-state/error-state.component';
import { SkeletonLoaderComponent } from '@shared/components/skeleton-loader/skeleton-loader.component';
import { BadgeComponent, type BadgeVariant } from '@shared/components/badge/badge.component';
import { CurrencyCompactPipe } from '@shared/pipes/currency-compact.pipe';
import { HumanizeEnumPipe } from '@shared/pipes/humanize-enum.pipe';
import { RelativeTimePipe } from '@shared/pipes/relative-time.pipe';
import type { OrderHistoryEntry } from '@features/dashboard/models/history.model';

const BADGE_VARIANT_BY_ORDER_STATUS: Record<string, BadgeVariant> = {
  FILLED: 'success',
  PARTIALLY_FILLED: 'info',
  REJECTED: 'danger',
  FAILED: 'danger',
  TIMEOUT: 'danger',
  CANCELLED: 'secondary',
};

/** The last N DB-persisted orders (`GET orders/history`) — same fixed-size recent-activity shape as RecentTradesComponent. */
@Component({
  selector: 'app-recent-orders',
  standalone: true,
  imports: [CardComponent, EmptyStateComponent, ErrorStateComponent, SkeletonLoaderComponent, BadgeComponent, CurrencyCompactPipe, HumanizeEnumPipe, RelativeTimePipe],
  templateUrl: './recent-orders.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class RecentOrdersComponent {
  readonly orders = input<OrderHistoryEntry[]>([]);
  readonly loading = input(false, { transform: booleanAttribute });
  readonly failed = input(false, { transform: booleanAttribute });

  readonly retry = output<void>();

  protected badgeVariantFor(status: string): BadgeVariant {
    return BADGE_VARIANT_BY_ORDER_STATUS[status] ?? 'secondary';
  }

  protected trackByOrderId(_index: number, order: OrderHistoryEntry): string {
    return order.id;
  }
}
