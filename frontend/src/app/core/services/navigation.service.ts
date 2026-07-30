import { Injectable, inject } from '@angular/core';
import { NavigationEnd, Router } from '@angular/router';
import { filter, map } from 'rxjs';
import { toSignal } from '@angular/core/rxjs-interop';
import { WINDOW } from '@core/tokens/window.token';

/**
 * Thin wrapper over Router — generic navigation helpers plus a signal of
 * the current URL, so components read navigation state the same
 * signal-based way they read everything else instead of subscribing to
 * router events themselves. Uses the WINDOW token (not the global
 * `window`) for history/reload, matching window.token.ts's own rule that
 * nothing in this app should reference `window` directly.
 */
@Injectable({ providedIn: 'root' })
export class NavigationService {
  private readonly router = inject(Router);
  private readonly window = inject(WINDOW);

  readonly currentUrl = toSignal(
    this.router.events.pipe(
      filter((event): event is NavigationEnd => event instanceof NavigationEnd),
      map((event) => event.urlAfterRedirects),
    ),
    { initialValue: this.router.url },
  );

  navigateTo(path: string | string[], queryParams?: Record<string, unknown>): void {
    const commands = Array.isArray(path) ? path : [path];
    void this.router.navigate(commands, { queryParams });
  }

  goBack(): void {
    this.window.history.back();
  }

  reload(): void {
    this.window.location.reload();
  }
}
