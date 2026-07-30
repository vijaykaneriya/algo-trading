import { InjectionToken } from '@angular/core';

/**
 * Injectable wrapper around the global `WebSocket` constructor — mirrors
 * `WINDOW`'s rationale exactly (see window.token.ts): nothing in this
 * app should reference `WebSocket` directly. Provides the *constructor*,
 * not an instance — `ConnectionManager` opens a new socket per connect
 * attempt, so a test substitutes a fake constructor here to make every
 * attempt observable/controllable instead of faking one shared instance.
 */
export const WEBSOCKET_CTOR = new InjectionToken<typeof WebSocket>('WEBSOCKET_CTOR', {
  providedIn: 'root',
  factory: () => WebSocket,
});
