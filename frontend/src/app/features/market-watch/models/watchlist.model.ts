/**
 * A user-defined grouping of instrument keys (== `Instrument.securityId`).
 * No backend watchlist-persistence endpoint exists (verified — see
 * README's Gap Analysis), so this is client-side only, persisted via
 * `StorageService` under `STORAGE_KEYS.marketWatchWatchlists`. "Future
 * cloud synchronization" (spec) is a documented extension point, not
 * built here — see `WatchlistService`'s own docstring.
 */
export interface Watchlist {
  id: string;
  name: string;
  instrumentKeys: string[];
  pinned: boolean;
}

/** Every user starts with one non-deletable default watchlist, matching how a real trading terminal always has at least one list to add instruments to. */
export const DEFAULT_WATCHLIST_ID = 'default';

export function createDefaultWatchlist(): Watchlist {
  return { id: DEFAULT_WATCHLIST_ID, name: 'My Watchlist', instrumentKeys: [], pinned: true };
}

export const MAX_RECENTLY_VIEWED = 20;
