import { ChangeDetectionStrategy, Component, computed, input, output, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Subject } from 'rxjs';
import { debounceTime, distinctUntilChanged } from 'rxjs/operators';

import { ButtonComponent } from '@shared/components/button/button.component';
import { BadgeComponent } from '@shared/components/badge/badge.component';
import type { RiskViolationFilters } from '@features/risk-center/models/risk-violation-filters.model';
import { emptyRiskViolationFilters } from '@features/risk-center/models/risk-violation-filters.model';

const DEBOUNCE_MS = 250;

/**
 * Search + rule filter over the Violations tab's already-loaded data,
 * plus reset/export. Refresh/auto-poll controls live on
 * `RiskCenterHeaderComponent` instead, not duplicated here — same
 * consolidation reasoning as Decision Center's toolbar.
 */
@Component({
  selector: 'app-risk-center-toolbar',
  standalone: true,
  imports: [ButtonComponent, BadgeComponent],
  templateUrl: './risk-center-toolbar.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class RiskCenterToolbarComponent {
  readonly filters = input<RiskViolationFilters>(emptyRiskViolationFilters());
  readonly rules = input<string[]>([]);
  readonly resultCount = input(0);

  readonly filtersChanged = output<RiskViolationFilters>();
  readonly exportClicked = output<void>();

  protected readonly queryText = signal('');
  private readonly queryInput$ = new Subject<string>();

  protected readonly hasActiveFilters = computed(() => {
    const f = this.filters();
    return f.rule !== null || f.search.trim().length > 0;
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

  protected onRuleChange(event: Event): void {
    const value = (event.target as HTMLSelectElement).value;
    this.emit({ ...this.filters(), rule: value === '' ? null : value });
  }

  protected resetFilters(): void {
    this.queryText.set('');
    this.emit(emptyRiskViolationFilters());
  }

  private emit(filters: RiskViolationFilters): void {
    this.filtersChanged.emit(filters);
  }
}
