import { ChangeDetectionStrategy, Component, computed, input, output, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Subject } from 'rxjs';
import { debounceTime, distinctUntilChanged } from 'rxjs/operators';

import { ButtonComponent } from '@shared/components/button/button.component';
import { BadgeComponent } from '@shared/components/badge/badge.component';
import type { Strategy, StrategyHealth, StrategyStatus } from '@features/strategy/models/strategy.model';
import type { StrategyFilters } from '@features/strategy/models/strategy-filters.model';
import { DEFAULT_STRATEGY_FILTERS } from '@features/strategy/models/strategy-filters.model';

const DEBOUNCE_MS = 250;
const STATUSES: StrategyStatus[] = ['INITIALIZING', 'RUNNING', 'PAUSED', 'DISABLED', 'WAITING'];
const HEALTHS: StrategyHealth[] = ['HEALTHY', 'WARNING', 'ERROR', 'OFFLINE'];

/**
 * Search (name/category/status/version/owner) + Category/Status/
 * Health/Execution-Mode filters + Refresh + a global enabled/total
 * count badge. Options for Category/Execution Mode are derived from the
 * `strategies` input already loaded by StrategyService — there's no
 * separate "list categories" endpoint, and none is needed.
 */
@Component({
  selector: 'app-strategy-toolbar',
  standalone: true,
  imports: [ButtonComponent, BadgeComponent],
  templateUrl: './strategy-toolbar.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class StrategyToolbarComponent {
  readonly strategies = input<Strategy[]>([]);
  readonly recentSearches = input<string[]>([]);
  readonly filters = input<StrategyFilters>(DEFAULT_STRATEGY_FILTERS);
  readonly refreshing = input(false);

  readonly filtersChanged = output<StrategyFilters>();
  readonly searchRecorded = output<string>();
  readonly refreshClicked = output<void>();

  protected readonly statuses = STATUSES;
  protected readonly healths = HEALTHS;

  protected readonly queryText = signal(this.filters().query);
  protected readonly suggestionsOpen = signal(false);
  private readonly queryInput$ = new Subject<string>();

  protected readonly categories = computed(() => [...new Set(this.strategies().map((s) => s.category))].sort());
  protected readonly executionModes = computed(() => [...new Set(this.strategies().map((s) => s.config.executionMode))].sort());

  protected readonly enabledCount = computed(() => this.strategies().filter((s) => s.status !== 'DISABLED').length);
  protected readonly totalCount = computed(() => this.strategies().length);

  protected readonly suggestions = computed(() => {
    const query = this.queryText().trim().toLowerCase();
    if (query.length === 0) return [];
    const names = [...new Set(this.strategies().map((s) => s.name))];
    return names.filter((name) => name.toLowerCase().includes(query)).slice(0, 8);
  });

  constructor() {
    this.queryInput$.pipe(debounceTime(DEBOUNCE_MS), distinctUntilChanged(), takeUntilDestroyed()).subscribe((query) => {
      this.emit({ ...this.filters(), query });
    });
  }

  protected onSearchInput(event: Event): void {
    const value = (event.target as HTMLInputElement).value;
    this.queryText.set(value);
    this.suggestionsOpen.set(value.trim().length > 0);
    this.queryInput$.next(value);
  }

  protected selectSuggestion(name: string): void {
    this.queryText.set(name);
    this.suggestionsOpen.set(false);
    this.searchRecorded.emit(name);
    this.emit({ ...this.filters(), query: name });
  }

  protected selectRecentSearch(query: string): void {
    this.queryText.set(query);
    this.emit({ ...this.filters(), query });
  }

  protected onSearchBlur(): void {
    setTimeout(() => this.suggestionsOpen.set(false), 150);
    const query = this.queryText().trim();
    if (query.length > 0) {
      this.searchRecorded.emit(query);
    }
  }

  protected onCategoryChange(event: Event): void {
    const value = (event.target as HTMLSelectElement).value;
    this.emit({ ...this.filters(), category: value === '' ? null : value });
  }

  protected onStatusChange(event: Event): void {
    const value = (event.target as HTMLSelectElement).value;
    this.emit({ ...this.filters(), status: value === '' ? null : (value as StrategyStatus) });
  }

  protected onHealthChange(event: Event): void {
    const value = (event.target as HTMLSelectElement).value;
    this.emit({ ...this.filters(), health: value === '' ? null : (value as StrategyHealth) });
  }

  protected onExecutionModeChange(event: Event): void {
    const value = (event.target as HTMLSelectElement).value;
    this.emit({ ...this.filters(), executionMode: value === '' ? null : value });
  }

  protected clearFilters(): void {
    this.queryText.set('');
    this.emit(DEFAULT_STRATEGY_FILTERS);
  }

  private emit(filters: StrategyFilters): void {
    this.filtersChanged.emit(filters);
  }
}
