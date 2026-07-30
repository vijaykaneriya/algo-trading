import { ChangeDetectionStrategy, Component, booleanAttribute, computed, input, output, signal } from '@angular/core';

import { EmptyStateComponent } from '@shared/components/empty-state/empty-state.component';
import { ErrorStateComponent } from '@shared/components/error-state/error-state.component';
import { SkeletonLoaderComponent } from '@shared/components/skeleton-loader/skeleton-loader.component';
import { RelativeTimePipe } from '@shared/pipes/relative-time.pipe';
import { PercentageFormatPipe } from '@shared/pipes/percentage-format.pipe';

import { DEFAULT_PAGE_SIZE, PAGE_SIZE_OPTIONS, VIOLATIONS_LARGE_RESULT_WARN_THRESHOLD } from '@features/risk-center/risk-center.constants';
import { RiskDecisionBadgeComponent } from '@features/risk-center/components/risk-decision-badge/risk-decision-badge.component';
import type { RiskEvaluation } from '@features/decision-center/models/risk-evaluation.model';
// Reused as-is, not duplicated — this pagination component is already 100% generic (pageIndex/totalPages/pageSize/pageSizeOptions/totalCount), no decision-specific logic.
import { DecisionPaginationComponent } from '@features/decision-center/components/decision-pagination/decision-pagination.component';

type SortColumn = 'timestamp' | 'rule' | 'status' | 'riskScore';
type SortDirection = 'asc' | 'desc';

/**
 * `/risk/violations` has no `limit` param — always returns the entire,
 * unbounded, never-trimmed list. Sort and pagination are both
 * presentation-local state owned here (same pattern as Decision
 * Center's `DecisionTableComponent`), and a size-disclosure banner
 * appears once the loaded set exceeds `VIOLATIONS_LARGE_RESULT_WARN_THRESHOLD`.
 */
@Component({
  selector: 'app-risk-violations-table',
  standalone: true,
  imports: [SkeletonLoaderComponent, ErrorStateComponent, EmptyStateComponent, RiskDecisionBadgeComponent, DecisionPaginationComponent, RelativeTimePipe, PercentageFormatPipe],
  templateUrl: './risk-violations-table.component.html',
  styles: [
    `
      .risk-violations-table__scroll {
        max-height: 60vh;
        overflow-y: auto;
      }
      .risk-violations-table__scroll thead th {
        position: sticky;
        top: 0;
        z-index: 1;
        background-color: var(--bs-body-bg);
      }
    `,
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class RiskViolationsTableComponent {
  readonly violations = input<RiskEvaluation[]>([]);
  readonly loading = input(false, { transform: booleanAttribute });
  readonly failed = input(false, { transform: booleanAttribute });

  readonly rowSelected = output<RiskEvaluation>();
  readonly retry = output<void>();

  protected readonly largeResultThreshold = VIOLATIONS_LARGE_RESULT_WARN_THRESHOLD;
  protected readonly showSizeBanner = computed(() => this.violations().length > VIOLATIONS_LARGE_RESULT_WARN_THRESHOLD);

  private readonly sortColumn = signal<SortColumn>('timestamp');
  private readonly sortDirection = signal<SortDirection>('desc');

  protected readonly pageIndex = signal(0);
  protected readonly pageSize = signal(DEFAULT_PAGE_SIZE);
  protected readonly pageSizeOptions = PAGE_SIZE_OPTIONS;

  protected readonly sortedViolations = computed(() => {
    const column = this.sortColumn();
    const direction = this.sortDirection() === 'asc' ? 1 : -1;
    return [...this.violations()].sort((a, b) => {
      const left = this.sortValue(a, column);
      const right = this.sortValue(b, column);
      if (typeof left === 'string' && typeof right === 'string') {
        return left.localeCompare(right) * direction;
      }
      return ((left as number) - (right as number)) * direction;
    });
  });

  protected readonly totalPages = computed(() => Math.max(1, Math.ceil(this.sortedViolations().length / this.pageSize())));

  protected readonly pagedViolations = computed(() => {
    const start = Math.min(this.pageIndex(), this.totalPages() - 1) * this.pageSize();
    return this.sortedViolations().slice(start, start + this.pageSize());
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

  protected trackByIndex(index: number): number {
    return index;
  }

  private sortValue(violation: RiskEvaluation, column: SortColumn): string | number {
    switch (column) {
      case 'timestamp':
        return violation.timestamp.getTime();
      case 'riskScore':
        return violation.riskScore;
      default:
        return String(violation[column] ?? '');
    }
  }
}
