import { ChangeDetectionStrategy, Component, booleanAttribute, computed, input, output, signal } from '@angular/core';

import { SkeletonLoaderComponent } from '@shared/components/skeleton-loader/skeleton-loader.component';
import { ErrorStateComponent } from '@shared/components/error-state/error-state.component';
import { EmptyStateComponent } from '@shared/components/empty-state/empty-state.component';
import { CurrencyCompactPipe } from '@shared/pipes/currency-compact.pipe';
import { HumanizeEnumPipe } from '@shared/pipes/humanize-enum.pipe';
import { FavoriteButtonComponent } from '@features/market-watch/components/favorite-button/favorite-button.component';
import { PriceChangeBadgeComponent } from '@features/market-watch/components/price-change-badge/price-change-badge.component';
import type { Instrument } from '@features/market-watch/models/instrument.model';

type SortColumn = 'tradingSymbol' | 'exchange' | 'lastPrice' | 'change' | 'changePercent' | 'volume' | 'status';
type SortDirection = 'asc' | 'desc';

/**
 * The spec's "Instrument List" table — Symbol/Exchange/LTP/Change/%Change/
 * Open/High/Low/Close/Volume/Status, sortable, sticky header, empty/
 * loading/error states. Receives an already-filtered `instruments` list
 * (search/exchange/type filtering happens in the parent, via
 * `MarketWatchComponent` composing `SearchBarComponent`'s output with
 * `MarketWatchService.instruments()`) — this component's own state is
 * only the sort column/direction, genuinely presentation-local.
 */
@Component({
  selector: 'app-instrument-table',
  standalone: true,
  imports: [SkeletonLoaderComponent, ErrorStateComponent, EmptyStateComponent, CurrencyCompactPipe, HumanizeEnumPipe, FavoriteButtonComponent, PriceChangeBadgeComponent],
  templateUrl: './instrument-table.component.html',
  // Bootstrap's own `.table` has no sticky-header utility — this is the
  // minimal CSS Bootstrap doesn't provide, scoped to this component only.
  styles: [
    `
      .instrument-table__scroll {
        max-height: 70vh;
        overflow-y: auto;
      }
      .instrument-table__scroll thead th {
        position: sticky;
        top: 0;
        z-index: 1;
        background-color: var(--bs-body-bg);
      }
    `,
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class InstrumentTableComponent {
  readonly instruments = input<Instrument[]>([]);
  readonly loading = input(false, { transform: booleanAttribute });
  readonly failed = input(false, { transform: booleanAttribute });
  readonly favoriteKeys = input<ReadonlySet<string>>(new Set());
  readonly selectedKey = input<string | null>(null);

  readonly rowSelected = output<string>();
  readonly favoriteToggled = output<string>();
  readonly retry = output<void>();

  private readonly sortColumn = signal<SortColumn>('tradingSymbol');
  private readonly sortDirection = signal<SortDirection>('asc');

  protected readonly sortedInstruments = computed(() => {
    const column = this.sortColumn();
    const direction = this.sortDirection() === 'asc' ? 1 : -1;
    return [...this.instruments()].sort((a, b) => {
      const left = a[column];
      const right = b[column];
      if (left === null && right === null) return 0;
      if (left === null) return 1;
      if (right === null) return -1;
      if (typeof left === 'string' && typeof right === 'string') {
        return left.localeCompare(right) * direction;
      }
      return ((left as number) - (right as number)) * direction;
    });
  });

  protected onSort(column: SortColumn): void {
    if (this.sortColumn() === column) {
      this.sortDirection.update((d) => (d === 'asc' ? 'desc' : 'asc'));
    } else {
      this.sortColumn.set(column);
      this.sortDirection.set('asc');
    }
  }

  protected sortIcon(column: SortColumn): string {
    if (this.sortColumn() !== column) return 'bi-arrow-down-up text-body-tertiary';
    return this.sortDirection() === 'asc' ? 'bi-sort-up' : 'bi-sort-down';
  }

  protected trackByKey(_index: number, instrument: Instrument): string {
    return instrument.key;
  }
}
