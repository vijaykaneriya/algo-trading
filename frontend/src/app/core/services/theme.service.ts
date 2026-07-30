import { Injectable, computed, effect, inject, signal } from '@angular/core';
import { DOCUMENT } from '@angular/common';
import { StorageService } from '@core/services/storage.service';
import { LoggerService } from '@core/services/logger.service';
import { STORAGE_KEYS } from '@core/constants/storage-keys.constants';
import type { ThemeMode } from '@core/constants/theme.constants';
import { THEME_CONSTANTS } from '@core/constants/theme.constants';

/**
 * Owns the app's light/dark/auto theme state as a signal, persists the
 * chosen mode, and applies it via Bootstrap 5.3's native
 * `data-bs-theme` attribute (no custom CSS variable scheme needed —
 * Bootstrap's own theming already reacts to that attribute, matching
 * this step's "do not customize Bootstrap source, override via SCSS"
 * rule: we set an attribute, SCSS does the rest).
 */
@Injectable({ providedIn: 'root' })
export class ThemeService {
  private readonly document = inject(DOCUMENT);
  private readonly storage = inject(StorageService);
  private readonly logger = inject(LoggerService);
  private readonly media = this.document.defaultView?.matchMedia?.('(prefers-color-scheme: dark)');

  readonly mode = signal<ThemeMode>(this.storage.get<ThemeMode>(STORAGE_KEYS.theme, THEME_CONSTANTS.default));

  /** The mode actually rendered — resolves 'auto' against the OS preference. */
  readonly resolvedTheme = computed<'light' | 'dark'>(() => {
    const mode = this.mode();
    if (mode === 'auto') {
      return this.media?.matches ? 'dark' : 'light';
    }
    return mode;
  });

  constructor() {
    this.media?.addEventListener('change', () => {
      if (this.mode() === 'auto') {
        this.applyTheme(this.resolvedTheme());
      }
    });

    effect(() => {
      this.applyTheme(this.resolvedTheme());
    });
  }

  setMode(mode: ThemeMode): void {
    this.mode.set(mode);
    this.storage.set(STORAGE_KEYS.theme, mode);
    this.logger.info(`ThemeService: mode changed to '${mode}'`);
  }

  toggle(): void {
    this.setMode(this.resolvedTheme() === 'dark' ? 'light' : 'dark');
  }

  private applyTheme(theme: 'light' | 'dark'): void {
    this.document.documentElement.setAttribute(THEME_CONSTANTS.attribute, theme);
  }
}
