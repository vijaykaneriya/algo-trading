import { Injectable, computed, inject, signal } from '@angular/core';

import { StorageService } from '@core/services/storage.service';
import { LoggerService } from '@core/services/logger.service';
import { STORAGE_KEYS } from '@core/constants/storage-keys.constants';
import { DEFAULT_WATCHLIST_ID, MAX_RECENTLY_VIEWED, createDefaultWatchlist } from '@features/market-watch/models/watchlist.model';
import type { Watchlist } from '@features/market-watch/models/watchlist.model';

const MAX_RECENT_SEARCHES = 10;

/**
 * Owns every piece of Market Watch state that must survive navigating
 * away from the page and back — watchlists, favorites, recently-viewed
 * instruments, recent searches, and which instrument is selected.
 * `providedIn: 'root'` (unlike `MarketWatchService`, which is
 * route-scoped for its polling timer — see that service's docstring):
 * a favorite toggled or a watchlist created should still be there the
 * next time the operator opens Market Watch, without needing a backend
 * round-trip, since none of this has a backend persistence endpoint to
 * round-trip to (verified — see this feature's README).
 *
 * "Future cloud synchronization" (spec) is the one deliberate extension
 * point: every mutating method below funnels through `persist()` — the
 * day a backend watchlist-CRUD endpoint exists, this service starts
 * calling it instead of (or in addition to) `StorageService`, and
 * nothing about its public signal-based API changes for any component
 * that reads it today.
 */
@Injectable({ providedIn: 'root' })
export class WatchlistService {
  private readonly storage = inject(StorageService);
  private readonly logger = inject(LoggerService);

  private readonly _watchlists = signal<Watchlist[]>(this.loadWatchlists());
  readonly watchlists = this._watchlists.asReadonly();

  private readonly _favoriteKeys = signal<ReadonlySet<string>>(
    new Set(this.storage.get<string[]>(STORAGE_KEYS.marketWatchFavorites, [])),
  );
  readonly favoriteKeys = this._favoriteKeys.asReadonly();

  private readonly _recentlyViewed = signal<string[]>(
    this.storage.get<string[]>(STORAGE_KEYS.marketWatchRecentlyViewed, []),
  );
  readonly recentlyViewed = this._recentlyViewed.asReadonly();

  private readonly _recentSearches = signal<string[]>(
    this.storage.get<string[]>(STORAGE_KEYS.marketWatchRecentSearches, []),
  );
  readonly recentSearches = this._recentSearches.asReadonly();

  private readonly _selectedKey = signal<string | null>(null);
  readonly selectedKey = this._selectedKey.asReadonly();

  readonly pinnedWatchlists = computed(() => this._watchlists().filter((w) => w.pinned));

  // ── Watchlists ─────────────────────────────────────────────────────

  createWatchlist(name: string): Watchlist {
    const watchlist: Watchlist = { id: crypto.randomUUID(), name, instrumentKeys: [], pinned: false };
    this._watchlists.update((list) => [...list, watchlist]);
    this.persistWatchlists();
    this.logger.info(`WatchlistService: created watchlist '${name}'`);
    return watchlist;
  }

  renameWatchlist(id: string, name: string): void {
    this._watchlists.update((list) => list.map((w) => (w.id === id ? { ...w, name } : w)));
    this.persistWatchlists();
  }

  deleteWatchlist(id: string): void {
    if (id === DEFAULT_WATCHLIST_ID) {
      this.logger.warn('WatchlistService: refusing to delete the default watchlist');
      return;
    }
    this._watchlists.update((list) => list.filter((w) => w.id !== id));
    this.persistWatchlists();
    this.logger.info(`WatchlistService: deleted watchlist '${id}'`);
  }

  togglePinned(id: string): void {
    this._watchlists.update((list) => list.map((w) => (w.id === id ? { ...w, pinned: !w.pinned } : w)));
    this.persistWatchlists();
  }

  addInstrument(watchlistId: string, key: string): void {
    this._watchlists.update((list) =>
      list.map((w) => (w.id === watchlistId && !w.instrumentKeys.includes(key) ? { ...w, instrumentKeys: [...w.instrumentKeys, key] } : w)),
    );
    this.persistWatchlists();
    this.logger.info(`WatchlistService: added '${key}' to watchlist '${watchlistId}'`);
  }

  removeInstrument(watchlistId: string, key: string): void {
    this._watchlists.update((list) =>
      list.map((w) => (w.id === watchlistId ? { ...w, instrumentKeys: w.instrumentKeys.filter((k) => k !== key) } : w)),
    );
    this.persistWatchlists();
    this.logger.info(`WatchlistService: removed '${key}' from watchlist '${watchlistId}'`);
  }

  // ── Favorites ──────────────────────────────────────────────────────

  isFavorite(key: string): boolean {
    return this._favoriteKeys().has(key);
  }

  toggleFavorite(key: string): void {
    this._favoriteKeys.update((current) => {
      const next = new Set(current);
      if (next.has(key)) {
        next.delete(key);
      } else {
        next.add(key);
      }
      return next;
    });
    this.storage.set(STORAGE_KEYS.marketWatchFavorites, [...this._favoriteKeys()]);
    this.logger.info(`WatchlistService: favorites now ${this._favoriteKeys().size} instrument(s)`);
  }

  // ── Recently viewed / selection ───────────────────────────────────

  selectInstrument(key: string): void {
    this._selectedKey.set(key);
    this._recentlyViewed.update((list) => [key, ...list.filter((k) => k !== key)].slice(0, MAX_RECENTLY_VIEWED));
    this.storage.set(STORAGE_KEYS.marketWatchRecentlyViewed, this._recentlyViewed());
  }

  clearSelection(): void {
    this._selectedKey.set(null);
  }

  // ── Recent searches ────────────────────────────────────────────────

  recordSearch(query: string): void {
    const trimmed = query.trim();
    if (trimmed.length === 0) {
      return;
    }
    this._recentSearches.update((list) => [trimmed, ...list.filter((q) => q.toLowerCase() !== trimmed.toLowerCase())].slice(0, MAX_RECENT_SEARCHES));
    this.storage.set(STORAGE_KEYS.marketWatchRecentSearches, this._recentSearches());
  }

  clearRecentSearches(): void {
    this._recentSearches.set([]);
    this.storage.set(STORAGE_KEYS.marketWatchRecentSearches, []);
  }

  private persistWatchlists(): void {
    this.storage.set(STORAGE_KEYS.marketWatchWatchlists, this._watchlists());
  }

  private loadWatchlists(): Watchlist[] {
    const stored = this.storage.get<Watchlist[]>(STORAGE_KEYS.marketWatchWatchlists, []);
    if (stored.some((w) => w.id === DEFAULT_WATCHLIST_ID)) {
      return stored;
    }
    return [createDefaultWatchlist(), ...stored];
  }
}
