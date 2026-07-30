import { ChangeDetectionStrategy, Component, booleanAttribute, computed, input, output, signal } from '@angular/core';

import { EmptyStateComponent } from '@shared/components/empty-state/empty-state.component';
import { ErrorStateComponent } from '@shared/components/error-state/error-state.component';
import { SkeletonLoaderComponent } from '@shared/components/skeleton-loader/skeleton-loader.component';
import { RelativeTimePipe } from '@shared/pipes/relative-time.pipe';
// Fourth reuse of this fully generic paginator (after Decision Center, Risk Center, Order Center) — no strategy-specific logic in it to duplicate.
import { DecisionPaginationComponent } from '@features/decision-center/components/decision-pagination/decision-pagination.component';

import { DEFAULT_PAGE_SIZE, PAGE_SIZE_OPTIONS } from '@features/strategy-builder/strategy-builder.constants';
import { BuilderStatusBadgeComponent } from '@features/strategy-builder/components/builder-status-badge/builder-status-badge.component';
import type { Strategy } from '@features/strategy/models/strategy.model';

type SortColumn = 'name' | 'category' | 'builderStatus' | 'version' | 'updatedAt';
type SortDirection = 'asc' | 'desc';

/** Sort/pagination owned locally as signals — same pattern as `OrderTableComponent`/`RiskViolationsTableComponent`. `name` is this feature's stable row key (strategies have no separate numeric id column exposed to the frontend; `name` is already the backend's own unique key). */
@Component({
  selector: 'app-strategy-list',
  standalone: true,
  imports: [SkeletonLoaderComponent, ErrorStateComponent, EmptyStateComponent, BuilderStatusBadgeComponent, DecisionPaginationComponent, RelativeTimePipe],
  templateUrl: './strategy-list.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class StrategyListComponent {
  readonly strategies = input<Strategy[]>([]);
  readonly loading = input(false, { transform: booleanAttribute });
  readonly failed = input(false, { transform: booleanAttribute });

  readonly opened = output<string>();
  readonly cloneClicked = output<string>();
  readonly deleteClicked = output<string>();
  readonly retry = output<void>();

  private readonly sortColumn = signal<SortColumn>('updatedAt');
  private readonly sortDirection = signal<SortDirection>('desc');

  protected readonly pageIndex = signal(0);
  protected readonly pageSize = signal(DEFAULT_PAGE_SIZE);
  protected readonly pageSizeOptions = PAGE_SIZE_OPTIONS;

  protected readonly sortedStrategies = computed(() => {
    const column = this.sortColumn();
    const direction = this.sortDirection() === 'asc' ? 1 : -1;
    return [...this.strategies()].sort((a, b) => {
      const left = this.sortValue(a, column);
      const right = this.sortValue(b, column);
      if (typeof left === 'string' && typeof right === 'string') return left.localeCompare(right) * direction;
      return ((left as number) - (right as number)) * direction;
    });
  });

  protected readonly totalPages = computed(() => Math.max(1, Math.ceil(this.sortedStrategies().length / this.pageSize())));

  protected readonly pagedStrategies = computed(() => {
    const start = Math.min(this.pageIndex(), this.totalPages() - 1) * this.pageSize();
    return this.sortedStrategies().slice(start, start + this.pageSize());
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

  protected trackByName(_index: number, strategy: Strategy): string {
    return strategy.name;
  }

  private sortValue(strategy: Strategy, column: SortColumn): string | number {
    switch (column) {
      case 'updatedAt':
        return strategy.updatedAt.getTime();
      default:
        return String(strategy[column] ?? '');
    }
  }
}
