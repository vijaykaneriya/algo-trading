import { TestBed } from '@angular/core/testing';
import { WatchlistService } from '@features/market-watch/services/watchlist.service';
import { DEFAULT_WATCHLIST_ID } from '@features/market-watch/models/watchlist.model';
import { provideTestAppEnvironment } from '@core/testing/app-environment.testing';

function setup(): WatchlistService {
  TestBed.configureTestingModule({ providers: [provideTestAppEnvironment()] });
  return TestBed.inject(WatchlistService);
}

describe('WatchlistService', () => {
  afterEach(() => localStorage.clear());

  it('starts with one pinned, empty default watchlist', () => {
    const service = setup();
    expect(service.watchlists()).toEqual([{ id: DEFAULT_WATCHLIST_ID, name: 'My Watchlist', instrumentKeys: [], pinned: true }]);
  });

  it('createWatchlist adds a new unpinned, empty watchlist', () => {
    const service = setup();
    const created = service.createWatchlist('My Options');
    expect(service.watchlists().length).toBe(2);
    expect(created.name).toBe('My Options');
    expect(created.pinned).toBe(false);
    expect(created.instrumentKeys).toEqual([]);
  });

  it('renameWatchlist renames only the matching watchlist', () => {
    const service = setup();
    const created = service.createWatchlist('Old Name');
    service.renameWatchlist(created.id, 'New Name');
    expect(service.watchlists().find((w) => w.id === created.id)?.name).toBe('New Name');
  });

  it('deleteWatchlist removes a custom watchlist but refuses to delete the default', () => {
    const service = setup();
    const created = service.createWatchlist('Temp');

    service.deleteWatchlist(DEFAULT_WATCHLIST_ID);
    expect(service.watchlists().some((w) => w.id === DEFAULT_WATCHLIST_ID)).toBe(true);

    service.deleteWatchlist(created.id);
    expect(service.watchlists().some((w) => w.id === created.id)).toBe(false);
  });

  it('togglePinned flips a watchlist\'s pinned flag', () => {
    const service = setup();
    const created = service.createWatchlist('Temp');
    expect(created.pinned).toBe(false);

    service.togglePinned(created.id);
    expect(service.watchlists().find((w) => w.id === created.id)?.pinned).toBe(true);

    service.togglePinned(created.id);
    expect(service.watchlists().find((w) => w.id === created.id)?.pinned).toBe(false);
  });

  it('pinnedWatchlists reflects only pinned watchlists', () => {
    const service = setup();
    const created = service.createWatchlist('Temp');
    expect(service.pinnedWatchlists().map((w) => w.id)).toEqual([DEFAULT_WATCHLIST_ID]);

    service.togglePinned(created.id);
    expect(service.pinnedWatchlists().map((w) => w.id).sort()).toEqual([DEFAULT_WATCHLIST_ID, created.id].sort());
  });

  it('addInstrument adds a key without duplicating it', () => {
    const service = setup();
    service.addInstrument(DEFAULT_WATCHLIST_ID, 'SEC-1');
    service.addInstrument(DEFAULT_WATCHLIST_ID, 'SEC-1');
    expect(service.watchlists().find((w) => w.id === DEFAULT_WATCHLIST_ID)?.instrumentKeys).toEqual(['SEC-1']);
  });

  it('removeInstrument removes a key', () => {
    const service = setup();
    service.addInstrument(DEFAULT_WATCHLIST_ID, 'SEC-1');
    service.removeInstrument(DEFAULT_WATCHLIST_ID, 'SEC-1');
    expect(service.watchlists().find((w) => w.id === DEFAULT_WATCHLIST_ID)?.instrumentKeys).toEqual([]);
  });

  it('toggleFavorite adds then removes a key from favoriteKeys', () => {
    const service = setup();
    expect(service.isFavorite('SEC-1')).toBe(false);

    service.toggleFavorite('SEC-1');
    expect(service.isFavorite('SEC-1')).toBe(true);

    service.toggleFavorite('SEC-1');
    expect(service.isFavorite('SEC-1')).toBe(false);
  });

  it('selectInstrument sets selectedKey and pushes onto recentlyViewed, most-recent-first, deduplicated', () => {
    const service = setup();
    service.selectInstrument('SEC-1');
    service.selectInstrument('SEC-2');
    service.selectInstrument('SEC-1');

    expect(service.selectedKey()).toBe('SEC-1');
    expect(service.recentlyViewed()).toEqual(['SEC-1', 'SEC-2']);
  });

  it('clearSelection resets selectedKey to null', () => {
    const service = setup();
    service.selectInstrument('SEC-1');
    service.clearSelection();
    expect(service.selectedKey()).toBeNull();
  });

  it('recordSearch pushes most-recent-first, deduplicates case-insensitively, ignores blank queries', () => {
    const service = setup();
    service.recordSearch('nifty');
    service.recordSearch('banknifty');
    service.recordSearch('NIFTY');
    service.recordSearch('   ');

    expect(service.recentSearches()).toEqual(['NIFTY', 'banknifty']);
  });

  it('clearRecentSearches empties the list', () => {
    const service = setup();
    service.recordSearch('nifty');
    service.clearRecentSearches();
    expect(service.recentSearches()).toEqual([]);
  });

  it('watchlists/favorites/recently-viewed/recent-searches all persist across a fresh service instance (page reload)', () => {
    const first = setup();
    first.createWatchlist('Persisted');
    first.toggleFavorite('SEC-1');
    first.selectInstrument('SEC-2');
    first.recordSearch('nifty');

    TestBed.resetTestingModule();
    const second = setup();

    expect(second.watchlists().some((w) => w.name === 'Persisted')).toBe(true);
    expect(second.isFavorite('SEC-1')).toBe(true);
    expect(second.recentlyViewed()).toEqual(['SEC-2']);
    expect(second.recentSearches()).toEqual(['nifty']);
  });
});
