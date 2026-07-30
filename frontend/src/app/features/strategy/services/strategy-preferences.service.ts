import { Injectable, inject, signal } from '@angular/core';

import { StorageService } from '@core/services/storage.service';
import { STORAGE_KEYS } from '@core/constants/storage-keys.constants';
import type { StrategyFilters } from '@features/strategy/models/strategy-filters.model';
import { DEFAULT_STRATEGY_FILTERS } from '@features/strategy/models/strategy-filters.model';

const MAX_RECENT_SEARCHES = 10;

/**
 * Everything about the Strategy Management page that should survive
 * navigating away and back — favorite strategy names, recent searches,
 * and the last-used filter selection — none of which has a backend
 * persistence endpoint (strategies themselves are backend-persisted;
 * *operator UI preferences* about them are not, matching
 * WatchlistService's own reasoning for Market Watch). `providedIn:
 * 'root'` for the same reason: unlike StrategyService's polling/realtime
 * lifecycle, these preferences should outlive one page visit.
 */
@Injectable({ providedIn: 'root' })
export class StrategyPreferencesService {
  private readonly storage = inject(StorageService);

  private readonly _favoriteNames = signal<ReadonlySet<string>>(
    new Set(this.storage.get<string[]>(STORAGE_KEYS.strategyFavorites, [])),
  );
  readonly favoriteNames = this._favoriteNames.asReadonly();

  private readonly _recentSearches = signal<string[]>(this.storage.get<string[]>(STORAGE_KEYS.strategyRecentSearches, []));
  readonly recentSearches = this._recentSearches.asReadonly();

  private readonly _filters = signal<StrategyFilters>(
    this.storage.get<StrategyFilters>(STORAGE_KEYS.strategyFilters, DEFAULT_STRATEGY_FILTERS),
  );
  readonly filters = this._filters.asReadonly();

  isFavorite(name: string): boolean {
    return this._favoriteNames().has(name);
  }

  toggleFavorite(name: string): void {
    this._favoriteNames.update((current) => {
      const next = new Set(current);
      if (next.has(name)) {
        next.delete(name);
      } else {
        next.add(name);
      }
      return next;
    });
    this.storage.set(STORAGE_KEYS.strategyFavorites, [...this._favoriteNames()]);
  }

  recordSearch(query: string): void {
    const trimmed = query.trim();
    if (trimmed.length === 0) {
      return;
    }
    this._recentSearches.update((list) => [trimmed, ...list.filter((q) => q.toLowerCase() !== trimmed.toLowerCase())].slice(0, MAX_RECENT_SEARCHES));
    this.storage.set(STORAGE_KEYS.strategyRecentSearches, this._recentSearches());
  }

  clearRecentSearches(): void {
    this._recentSearches.set([]);
    this.storage.set(STORAGE_KEYS.strategyRecentSearches, []);
  }

  setFilters(filters: StrategyFilters): void {
    this._filters.set(filters);
    this.storage.set(STORAGE_KEYS.strategyFilters, filters);
  }

  resetFilters(): void {
    this.setFilters(DEFAULT_STRATEGY_FILTERS);
  }
}
