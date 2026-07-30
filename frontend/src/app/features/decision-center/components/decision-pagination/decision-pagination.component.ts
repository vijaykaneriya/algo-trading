import { ChangeDetectionStrategy, Component, computed, input, output } from '@angular/core';

/**
 * Purely client-side paginator — `/decision/history` has no offset/cursor
 * param, so there is nothing server-side to page against. Fully generic;
 * reused as-is by `risk-center` and `order-center` for their own
 * client-paginated tables (see each feature's README) — `itemLabel` lets
 * each caller name what's being counted without forking the component.
 */
@Component({
  selector: 'app-decision-pagination',
  standalone: true,
  templateUrl: './decision-pagination.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class DecisionPaginationComponent {
  readonly pageIndex = input.required<number>();
  readonly totalPages = input.required<number>();
  readonly pageSize = input.required<number>();
  readonly pageSizeOptions = input<readonly number[]>([10, 20, 50, 100]);
  readonly totalCount = input(0);
  readonly itemLabel = input('decisions');

  readonly pageChanged = output<number>();
  readonly pageSizeChanged = output<number>();

  protected readonly canGoPrevious = computed(() => this.pageIndex() > 0);
  protected readonly canGoNext = computed(() => this.pageIndex() < this.totalPages() - 1);

  protected onPageSizeChange(event: Event): void {
    this.pageSizeChanged.emit(Number((event.target as HTMLSelectElement).value));
  }
}
