export type ThemeMode = 'light' | 'dark' | 'auto';

export const THEME_CONSTANTS = {
  default: 'auto' as ThemeMode,
  attribute: 'data-bs-theme',
} as const;
