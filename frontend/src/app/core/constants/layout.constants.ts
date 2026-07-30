/** Mirrors Bootstrap 5.3's default grid breakpoints (in px) — the single source of truth for any JS-side responsive logic (WindowService). */
export const LAYOUT_BREAKPOINTS = {
  sm: 576,
  md: 768,
  lg: 992,
  xl: 1200,
  xxl: 1400,
} as const;

export const LAYOUT_CONSTANTS = {
  sidebarExpandedWidthPx: 260,
  sidebarCollapsedWidthPx: 72,
  headerHeightPx: 56,
  footerHeightPx: 40,
} as const;
