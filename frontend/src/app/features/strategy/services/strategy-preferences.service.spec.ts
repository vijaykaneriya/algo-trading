import { TestBed } from '@angular/core/testing';
import { StrategyPreferencesService } from '@features/strategy/services/strategy-preferences.service';
import { DEFAULT_STRATEGY_FILTERS } from '@features/strategy/models/strategy-filters.model';
import { provideTestAppEnvironment } from '@core/testing/app-environment.testing';

function setup(): StrategyPreferencesService {
  TestBed.resetTestingModule();
  TestBed.configureTestingModule({ providers: [provideTestAppEnvironment()] });
  return TestBed.inject(StrategyPreferencesService);
}

describe('StrategyPreferencesService', () => {
  afterEach(() => localStorage.clear());

  it('starts with no favorites, no recent searches, and default filters', () => {
    const service = setup();
    expect(service.favoriteNames().size).toBe(0);
    expect(service.recentSearches()).toEqual([]);
    expect(service.filters()).toEqual(DEFAULT_STRATEGY_FILTERS);
  });

  it('toggleFavorite adds then removes a strategy name, persisting across a fresh injection', () => {
    const service = setup();
    service.toggleFavorite('Demo');
    expect(service.isFavorite('Demo')).toBe(true);

    const reloaded = setup();
    expect(reloaded.isFavorite('Demo')).toBe(true);

    reloaded.toggleFavorite('Demo');
    expect(reloaded.isFavorite('Demo')).toBe(false);
  });

  it('recordSearch de-duplicates case-insensitively and caps at 10 entries, most recent first', () => {
    const service = setup();
    service.recordSearch('demo');
    service.recordSearch('Alpha');
    service.recordSearch('DEMO');
    expect(service.recentSearches()).toEqual(['DEMO', 'Alpha']);

    for (let i = 0; i < 15; i++) {
      service.recordSearch(`query-${i}`);
    }
    expect(service.recentSearches().length).toBe(10);
    expect(service.recentSearches()[0]).toBe('query-14');
  });

  it('recordSearch ignores blank queries', () => {
    const service = setup();
    service.recordSearch('   ');
    expect(service.recentSearches()).toEqual([]);
  });

  it('clearRecentSearches empties the list and persists the change', () => {
    const service = setup();
    service.recordSearch('demo');
    service.clearRecentSearches();
    expect(service.recentSearches()).toEqual([]);
    expect(setup().recentSearches()).toEqual([]);
  });

  it('setFilters replaces the filters and persists across a fresh injection', () => {
    const service = setup();
    service.setFilters({ query: 'ema', category: 'momentum', status: 'RUNNING', health: 'HEALTHY', executionMode: 'PAPER' });
    expect(service.filters().category).toBe('momentum');

    const reloaded = setup();
    expect(reloaded.filters()).toEqual({ query: 'ema', category: 'momentum', status: 'RUNNING', health: 'HEALTHY', executionMode: 'PAPER' });
  });

  it('resetFilters restores defaults', () => {
    const service = setup();
    service.setFilters({ query: 'ema', category: 'momentum', status: 'RUNNING', health: 'HEALTHY', executionMode: 'PAPER' });
    service.resetFilters();
    expect(service.filters()).toEqual(DEFAULT_STRATEGY_FILTERS);
  });
});
