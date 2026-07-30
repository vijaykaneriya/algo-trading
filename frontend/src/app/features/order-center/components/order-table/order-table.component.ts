import { ChangeDetectionStrategy, Component, booleanAttribute, computed, input, output, signal } from '@angular/core';

import { EmptyStateComponent } from '@shared/components/empty-state/empty-state.component';
import { ErrorStateComponent } from '@shared/components/error-state/error-state.component';
import { SkeletonLoaderComponent } from '@shared/components/skeleton-loader/skeleton-loader.component';
import { RelativeTimePipe } from '@shared/pipes/relative-time.pipe';

import { DEFAULT_PAGE_SIZE, PAGE_SIZE_OPTIONS } from '@features/order-center/order-center.constants';
import { OrderStatusBadgeComponent } from '@features/order-center/components/order-status-badge/order-status-badge.component';
import type { Order } from '@features/order-center/models/order.model';
// Reused as-is, not duplicated — this pagination component is already 100% generic, no order-specific logic (third reuse after Decision Center and Risk Center).
import { DecisionPaginationComponent } from '@features/decision-center/components/decision-pagination/decision-pagination.component';

type SortColumn = 'id' | 'symbol' | 'side' | 'quantity' | 'status' | 'filledPrice' | 'placedAt';
type SortDirection = 'asc' | 'desc';

/**
 * `id` is a real, stable Postgres row ID (the first stable ID across
 * all three `*-center` features) — trackBy and row selection both key
 * on it directly, no composite-key workaround needed. Sort and
 * pagination are both presentation-local state owned here (same pattern
 * as `DecisionTableComponent`/`RiskViolationsTableComponent`).
 *
 * "Order Type"/"Filled Quantity"/"Strategy"/"Rejection Reason" are
 * deliberately NOT columns here — `OrderHistoryResponse` doesn't
 * serialize them even though the DB row has them (see `order.model.ts`);
 * they become real again in the Execution tab if best-effort enrichment
 * matches. Resizable columns use a lightweight CSS-only `resize:
 * horizontal` wrapper — no JS drag-resize library, no new dependency.
 */
@Component({
  selector: 'app-order-table',
  standalone: true,
  imports: [SkeletonLoaderComponent, ErrorStateComponent, EmptyStateComponent, OrderStatusBadgeComponent, DecisionPaginationComponent, RelativeTimePipe],
  templateUrl: './order-table.component.html',
  styles: [
    `
      .order-table__scroll {
        max-height: 60vh;
        overflow-y: auto;
      }
      .order-table__scroll thead th {
        position: sticky;
        top: 0;
        z-index: 1;
        background-color: var(--bs-body-bg);
      }
      .order-table__resize {
        display: inline-block;
        resize: horizontal;
        overflow: auto;
        min-width: 4rem;
        max-width: 24rem;
      }
    `,
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class OrderTableComponent {
  readonly orders = input<Order[]>([]);
  readonly loading = input(false, { transform: booleanAttribute });
  readonly failed = input(false, { transform: booleanAttribute });
  readonly selectedOrderId = input<string | null>(null);

  readonly rowSelected = output<string>();
  readonly retry = output<void>();

  private readonly sortColumn = signal<SortColumn>('placedAt');
  private readonly sortDirection = signal<SortDirection>('desc');

  protected readonly pageIndex = signal(0);
  protected readonly pageSize = signal(DEFAULT_PAGE_SIZE);
  protected readonly pageSizeOptions = PAGE_SIZE_OPTIONS;

  protected readonly sortedOrders = computed(() => {
    const column = this.sortColumn();
    const direction = this.sortDirection() === 'asc' ? 1 : -1;
    return [...this.orders()].sort((a, b) => {
      const left = this.sortValue(a, column);
      const right = this.sortValue(b, column);
      if (typeof left === 'string' && typeof right === 'string') {
        return left.localeCompare(right) * direction;
      }
      return ((left as number) - (right as number)) * direction;
    });
  });

  protected readonly totalPages = computed(() => Math.max(1, Math.ceil(this.sortedOrders().length / this.pageSize())));

  protected readonly pagedOrders = computed(() => {
    const start = Math.min(this.pageIndex(), this.totalPages() - 1) * this.pageSize();
    return this.sortedOrders().slice(start, start + this.pageSize());
  });

  protected onSort(column: SortColumn): void {
    if (this.sortColumn() === column) {
      this.sortDirection.update((d) => (d === 'asc' ? 'desc' : 'asc'));
    } else {
      this.sortColumn.set(column);
      this.sortDirection.set('desc');
    }
  }

  protected sortIcon(column: SortColumn): string {
    if (this.sortColumn() !== column) return 'bi-arrow-down-up text-body-tertiary';
    return this.sortDirection() === 'asc' ? 'bi-sort-up' : 'bi-sort-down';
  }

  protected onPageChange(pageIndex: number): void {
    this.pageIndex.set(pageIndex);
  }

  protected onPageSizeChange(pageSize: number): void {
    this.pageSize.set(pageSize);
    this.pageIndex.set(0);
  }

  protected trackById(_index: number, order: Order): string {
    return order.id;
  }

  private sortValue(order: Order, column: SortColumn): string | number {
    switch (column) {
      case 'placedAt':
        return order.placedAt.getTime();
      case 'quantity':
        return order.quantity;
      case 'filledPrice':
        return order.filledPrice ?? -1;
      default:
        return String(order[column] ?? '');
    }
  }
}
