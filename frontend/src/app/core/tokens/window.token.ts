import { InjectionToken } from '@angular/core';

/**
 * Injectable wrapper around the global `window` object — nothing in this
 * app should reference `window` directly. Makes WindowService (and
 * anything using it) trivially testable, and is the seam a future SSR
 * step would need anyway.
 */
export const WINDOW = new InjectionToken<Window>('WINDOW', {
  providedIn: 'root',
  factory: () => window,
});
