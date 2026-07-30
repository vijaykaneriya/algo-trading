import { Injectable, inject } from '@angular/core';
import { LoggerService } from '@core/services/logger.service';

/**
 * Thin, safe wrapper around localStorage/sessionStorage — JSON
 * (de)serialization plus a try/catch around every call (private
 * browsing / storage-disabled / quota-exceeded must degrade to "nothing
 * persisted", never throw into application code). Nothing outside this
 * service should touch `localStorage`/`sessionStorage` directly.
 *
 * Every method defaults to `localStorage` (survives a browser restart).
 * Pass `persistent: false` to use `sessionStorage` instead (cleared when
 * the tab/browser closes) — TokenService's only consumer of this today,
 * for a "Remember Me" that's unchecked at login.
 */
@Injectable({ providedIn: 'root' })
export class StorageService {
  private readonly logger = inject(LoggerService);

  get<T>(key: string, fallback: T, persistent = true): T {
    try {
      const raw = this.backend(persistent).getItem(key);
      if (raw === null) {
        return fallback;
      }
      return JSON.parse(raw) as T;
    } catch (error) {
      this.logger.warn(`StorageService: failed to read '${key}', using fallback`, error);
      return fallback;
    }
  }

  set<T>(key: string, value: T, persistent = true): void {
    try {
      this.backend(persistent).setItem(key, JSON.stringify(value));
    } catch (error) {
      this.logger.warn(`StorageService: failed to write '${key}'`, error);
    }
  }

  remove(key: string, persistent = true): void {
    try {
      this.backend(persistent).removeItem(key);
    } catch (error) {
      this.logger.warn(`StorageService: failed to remove '${key}'`, error);
    }
  }

  /** Removes `key` from BOTH backends — for values (like tokens) whose persistence tier can change between writes (Remember Me toggled differently across logins). */
  removeFromBoth(key: string): void {
    this.remove(key, true);
    this.remove(key, false);
  }

  private backend(persistent: boolean): Storage {
    return persistent ? localStorage : sessionStorage;
  }
}
