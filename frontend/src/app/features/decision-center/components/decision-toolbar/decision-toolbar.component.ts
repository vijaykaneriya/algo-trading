import { ChangeDetectionStrategy, Component, computed, input, output, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Subject } from 'rxjs';
import { debounceTime, distinctUntilChanged } from 'rxjs/operators';

import { ButtonComponent } from '@shared/components/button/button.component';
import { BadgeComponent } from '@shared/components/badge/badge.component';

import { DecisionColumnVisibilityComponent } from '@features/decision-center/components/decision-column-visibility/decision-column-visibility.component';
import type { DecisionColumnKey } from '@features/decision-center/components/decision-table/decision-table.component';
import type { DecisionStatus } from '@features/decision-center/models/decision.model';
import type { DecisionFilters } from '@features/decision-center/models/decision-filters.model';
import { emptyDecisionFilters } from '@features/decision-center/models/decision-filters.model';

const DEBOUNCE_MS = 250;
const STATUSES: DecisionStatus[] = ['APPROVED', 'REJECTED', 'WAIT', 'HOLD'];

/**
 * Search + status/strategy/underlying filters + reset + export + column
 * visibility. Refresh / auto-poll toggle live on `DecisionCenterHeaderComponent`
 * instead, not duplicated here — there is exactly one refresh control in
 * this feature, matching the original spec's "Toolbar: Refresh, Auto
 * Refresh, ... Connection Status" only in *intent* (the header is where
 * "is this live" honesty lives, so it owns that whole cluster).
 */
@Component({
  selector: 'app-decision-toolbar',
  standalone: true,
  imports: [ButtonComponent, BadgeComponent, DecisionColumnVisibilityComponent],
  templateUrl: './decision-toolbar.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class DecisionToolbarComponent {
  readonly filters = input<DecisionFilters>(emptyDecisionFilters());
  readonly strategyNames = input<string[]>([]);
  readonly underlyings = input<string[]>([]);
  readonly visibleColumns = input.required<ReadonlySet<DecisionColumnKey>>();
  readonly resultCount = input(0);

  readonly filtersChanged = output<DecisionFilters>();
  readonly visibleColumnsChanged = output<ReadonlySet<DecisionColumnKey>>();
  readonly exportClicked = output<void>();

  protected readonly statuses = STATUSES;
  protected readonly queryText = signal('');
  private readonly queryInput$ = new Subject<string>();

  protected readonly hasActiveFilters = computed(() => {
    const f = this.filters();
    return f.statuses.length > 0 || f.strategyName !== null || f.underlying !== null || f.search.trim().length > 0;
  });

  constructor() {
    this.queryInput$.pipe(debounceTime(DEBOUNCE_MS), distinctUntilChanged(), takeUntilDestroyed()).subscribe((search) => {
      this.emit({ ...this.filters(), search });
    });
  }

  protected onSearchInput(event: Event): void {
    const value = (event.target as HTMLInputElement).value;
    this.queryText.set(value);
    this.queryInput$.next(value);
  }

  protected toggleStatus(status: DecisionStatus): void {
    const current = this.filters().statuses;
    const next = current.includes(status) ? current.filter((s) => s !== status) : [...current, status];
    this.emit({ ...this.filters(), statuses: next });
  }

  protected onStrategyChange(event: Event): void {
    const value = (event.target as HTMLSelectElement).value;
    this.emit({ ...this.filters(), strategyName: value === '' ? null : value });
  }

  protected onUnderlyingChange(event: Event): void {
    const value = (event.target as HTMLSelectElement).value;
    this.emit({ ...this.filters(), underlying: value === '' ? null : value });
  }

  protected resetFilters(): void {
    this.queryText.set('');
    this.emit(emptyDecisionFilters());
  }

  private emit(filters: DecisionFilters): void {
    this.filtersChanged.emit(filters);
  }
}
