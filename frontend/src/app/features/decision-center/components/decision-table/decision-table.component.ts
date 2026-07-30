import { ChangeDetectionStrategy, Component, booleanAttribute, computed, input, output, signal } from '@angular/core';

import { EmptyStateComponent } from '@shared/components/empty-state/empty-state.component';
import { ErrorStateComponent } from '@shared/components/error-state/error-state.component';
import { SkeletonLoaderComponent } from '@shared/components/skeleton-loader/skeleton-loader.component';
import { PercentageFormatPipe } from '@shared/pipes/percentage-format.pipe';
import { RelativeTimePipe } from '@shared/pipes/relative-time.pipe';

import { DEFAULT_PAGE_SIZE, PAGE_SIZE_OPTIONS } from '@features/decision-center/decision-center.constants';
import { ConfidenceBadgeComponent } from '@features/decision-center/components/confidence-badge/confidence-badge.component';
import { DecisionPaginationComponent } from '@features/decision-center/components/decision-pagination/decision-pagination.component';
import { DecisionStatusBadgeComponent } from '@features/decision-center/components/decision-status-badge/decision-status-badge.component';
import type { Decision } from '@features/decision-center/models/decision.model';
import { toDecisionKey } from '@features/decision-center/models/decision.model';

export type DecisionColumnKey =
  | 'decisionTimestamp'
  | 'instrument'
  | 'underlying'
  | 'strategyName'
  | 'signalDirection'
  | 'status'
  | 'confidenceScore'
  | 'scannerScore'
  | 'contextScore';

/**
 * The columns below are exactly the fields `DecisionResultResponse`
 * actually returns (see `decision.model.ts`). The original spec's
 * "Risk Status" / "Execution Status" / "Priority" / "Latency" /
 * "Operator Notes" columns are deliberately NOT here — none of those
 * exist on a decision row-level (risk/execution status would need a
 * best-effort correlation per row, too expensive and too misleading to
 * run for every row in a table; see the detail dialog's Risk Evaluation
 * / Execution Readiness tabs for that, clearly disclosed as best-effort
 * there). "Priority" belongs to `StrategyConfig`, not a decision.
 * "Operator Notes" has no backend field to persist to. See this
 * feature's README "Known data gaps".
 */
export const DECISION_COLUMNS: { key: DecisionColumnKey; label: string; sortable: boolean }[] = [
  { key: 'decisionTimestamp', label: 'Timestamp', sortable: true },
  { key: 'instrument', label: 'Instrument', sortable: true },
  { key: 'underlying', label: 'Underlying', sortable: true },
  { key: 'strategyName', label: 'Strategy', sortable: true },
  { key: 'signalDirection', label: 'Direction', sortable: false },
  { key: 'status', label: 'Decision', sortable: true },
  { key: 'confidenceScore', label: 'Confidence', sortable: true },
  { key: 'scannerScore', label: 'Scanner Score', sortable: true },
  { key: 'contextScore', label: 'Context Score', sortable: true },
];

type SortDirection = 'asc' | 'desc';

/**
 * Sortable, sticky-header, client-side-paginated table over the already
 * filtered (but not yet paged/sorted) decision list. Sort and pagination
 * are both presentation-local state owned here — same pattern as
 * `InstrumentTableComponent`'s own sort signals — since neither has any
 * meaning to persist beyond this view, and `/decision/history` has no
 * server-side offset param to page against anyway.
 */
@Component({
  selector: 'app-decision-table',
  standalone: true,
  imports: [
    SkeletonLoaderComponent,
    ErrorStateComponent,
    EmptyStateComponent,
    DecisionStatusBadgeComponent,
    ConfidenceBadgeComponent,
    DecisionPaginationComponent,
    RelativeTimePipe,
    PercentageFormatPipe,
  ],
  templateUrl: './decision-table.component.html',
  styles: [
    `
      .decision-table__scroll {
        max-height: 60vh;
        overflow-y: auto;
      }
      .decision-table__scroll thead th {
        position: sticky;
        top: 0;
        z-index: 1;
        background-color: var(--bs-body-bg);
      }
    `,
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class DecisionTableComponent {
  readonly decisions = input<Decision[]>([]);
  readonly loading = input(false, { transform: booleanAttribute });
  readonly failed = input(false, { transform: booleanAttribute });
  readonly selectedKey = input<string | null>(null);
  readonly visibleColumns = input<ReadonlySet<DecisionColumnKey>>(new Set(DECISION_COLUMNS.map((c) => c.key)));

  readonly rowSelected = output<string>();
  readonly retry = output<void>();

  protected readonly columns = computed(() => DECISION_COLUMNS.filter((c) => this.visibleColumns().has(c.key)));

  private readonly sortColumn = signal<DecisionColumnKey>('decisionTimestamp');
  private readonly sortDirection = signal<SortDirection>('desc');

  protected readonly pageIndex = signal(0);
  protected readonly pageSize = signal(DEFAULT_PAGE_SIZE);
  protected readonly pageSizeOptions = PAGE_SIZE_OPTIONS;

  protected readonly sortedDecisions = computed(() => {
    const column = this.sortColumn();
    const direction = this.sortDirection() === 'asc' ? 1 : -1;
    return [...this.decisions()].sort((a, b) => {
      const left = this.sortValue(a, column);
      const right = this.sortValue(b, column);
      if (typeof left === 'string' && typeof right === 'string') {
        return left.localeCompare(right) * direction;
      }
      return ((left as number) - (right as number)) * direction;
    });
  });

  protected readonly totalPages = computed(() => Math.max(1, Math.ceil(this.sortedDecisions().length / this.pageSize())));

  protected readonly pagedDecisions = computed(() => {
    const start = Math.min(this.pageIndex(), this.totalPages() - 1) * this.pageSize();
    return this.sortedDecisions().slice(start, start + this.pageSize());
  });

  protected onSort(column: DecisionColumnKey): void {
    if (this.sortColumn() === column) {
      this.sortDirection.update((d) => (d === 'asc' ? 'desc' : 'asc'));
    } else {
      this.sortColumn.set(column);
      this.sortDirection.set('desc');
    }
  }

  protected sortIcon(column: DecisionColumnKey): string {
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

  protected trackByKey(_index: number, decision: Decision): string {
    return toDecisionKey(decision);
  }

  protected keyOf(decision: Decision): string {
    return toDecisionKey(decision);
  }

  private sortValue(decision: Decision, column: DecisionColumnKey): string | number {
    switch (column) {
      case 'decisionTimestamp':
        return decision.decisionTimestamp.getTime();
      case 'confidenceScore':
        return decision.confidenceScore;
      case 'scannerScore':
        return decision.scannerScore ?? -1;
      case 'contextScore':
        return decision.contextScore ?? -1;
      default:
        return String((decision as unknown as Record<string, unknown>)[column] ?? '');
    }
  }
}
