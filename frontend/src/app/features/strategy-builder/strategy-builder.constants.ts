/** No polling here — unlike Decision/Risk/Order Center, this feature is an editor, not a live monitoring console; there is nothing to auto-refresh. */
export const DEFAULT_PAGE_SIZE = 10;
export const PAGE_SIZE_OPTIONS = [10, 20, 50, 100] as const;
