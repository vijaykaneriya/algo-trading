/** Every localStorage/sessionStorage key this app uses, prefixed to avoid colliding with anything else on the origin. */
export const STORAGE_KEYS = {
  theme: 'atp.theme',
  sidebarExpanded: 'atp.sidebar.expanded',
  sidebarPinned: 'atp.sidebar.pinned',
  accessToken: 'atp.auth.access-token',
  refreshToken: 'atp.auth.refresh-token',
  tokenExpiresAt: 'atp.auth.token-expires-at',
  rememberMe: 'atp.auth.remember-me',
  marketWatchWatchlists: 'atp.market-watch.watchlists',
  marketWatchFavorites: 'atp.market-watch.favorites',
  marketWatchRecentlyViewed: 'atp.market-watch.recently-viewed',
  marketWatchRecentSearches: 'atp.market-watch.recent-searches',
  strategyFavorites: 'atp.strategy.favorites',
  strategyRecentSearches: 'atp.strategy.recent-searches',
  strategyFilters: 'atp.strategy.filters',
} as const;
