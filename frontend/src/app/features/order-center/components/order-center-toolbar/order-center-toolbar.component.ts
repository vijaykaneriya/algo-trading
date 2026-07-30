import { ChangeDetectionStrategy, Component, computed, input, output, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Subject } from 'rxjs';
import { debounceTime, distinctUntilChanged } from 'rxjs/operators';

import { ButtonComponent } from '@shared/components/button/button.component';
import { BadgeComponent } from '@shared/components/badge/badge.component';
import type { OrderStatus } from '@features/dashboard/models/broker.model';
import type { OrderFilters } from '@features/order-center/models/order-filters.model';
import { emptyOrderFilters } from '@features/order-center/models/order-filters.model';

const DEBOUNCE_MS = 250;
const STATUSES: OrderStatus[] = ['PENDING', 'SUBMITTED', 'OPEN', 'ACCEPTED', 'PARTIALLY_FILLED', 'FILLED', 'CANCELLED', 'REJECTED', 'FAILED', 'TIMEOUT'];

/**
 * Symbol search (the one real server-side filter, debounced — every
 * keystroke that settles re-triggers `OrderCenterService.refresh()` via
 * `setFilters()`) + client-only status filter + free-text search over
 * already-loaded rows + reset + CSV export. Refresh/auto-poll live on
 * `OrderCenterHeaderComponent` instead, not duplicated here — same
 * consolidation reasoning as Decision Center's and Risk Center's toolbars.
 */
@Component({
  selector: 'app-order-center-toolbar',
  standalone: true,
  imports: [ButtonComponent, BadgeComponent],
  templateUrl: './order-center-toolbar.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class OrderCenterToolbarComponent {
  readonly filters = input<OrderFilters>(emptyOrderFilters());
  readonly resultCount = input(0);

  readonly filtersChanged = output<OrderFilters>();
  readonly exportClicked = output<void>();

  protected readonly statuses = STATUSES;
  protected readonly symbolText = signal('');
  protected readonly searchText = signal('');
  private readonly symbolInput$ = new Subject<string>();
  private readonly searchInput$ = new Subject<string>();

  protected readonly hasActiveFilters = computed(() => {
    const f = this.filters();
    return f.symbol.trim().length > 0 || f.status !== null || f.search.trim().length > 0;
  });

  constructor() {
    this.symbolInput$.pipe(debounceTime(DEBOUNCE_MS), distinctUntilChanged(), takeUntilDestroyed()).subscribe((symbol) => {
      this.emit({ ...this.filters(), symbol });
    });
    this.searchInput$.pipe(debounceTime(DEBOUNCE_MS), distinctUntilChanged(), takeUntilDestroyed()).subscribe((search) => {
      this.emit({ ...this.filters(), search });
    });
  }

  protected onSymbolInput(event: Event): void {
    const value = (event.target as HTMLInputElement).value;
    this.symbolText.set(value);
    this.symbolInput$.next(value);
  }

  protected onSearchInput(event: Event): void {
    const value = (event.target as HTMLInputElement).value;
    this.searchText.set(value);
    this.searchInput$.next(value);
  }

  protected onStatusChange(event: Event): void {
    const value = (event.target as HTMLSelectElement).value;
    this.emit({ ...this.filters(), status: value === '' ? null : (value as OrderStatus) });
  }

  protected resetFilters(): void {
    this.symbolText.set('');
    this.searchText.set('');
    this.emit(emptyOrderFilters());
  }

  private emit(filters: OrderFilters): void {
    this.filtersChanged.emit(filters);
  }
}
