import type { CanActivateFn } from '@angular/router';
import { inject } from '@angular/core';
import { Router } from '@angular/router';
import { AuthService } from '@core/auth/auth.service';
import { APP_ROUTES } from '@core/constants/routes.constants';

/**
 * Protects a route from unauthenticated access — redirects to `/login`
 * (via a UrlTree, not an imperative `router.navigate()`, so the
 * currently-in-progress navigation itself is what redirects, not a
 * second one racing it) with the originally-requested URL preserved as
 * a `redirectTo` query param, so LoginComponent can send the user back
 * where they meant to go after a successful login.
 *
 * Safe to run immediately: by the time any guard executes,
 * `provideAppInitializer` (app.config.ts) has already resolved
 * `AuthService.restoreSession()`, so `isAuthenticated()` here is never
 * evaluated mid-restore.
 */
export const authGuard: CanActivateFn = (_route, state) => {
  const auth = inject(AuthService);
  const router = inject(Router);

  if (auth.isAuthenticated()) {
    return true;
  }

  return router.createUrlTree([`/${APP_ROUTES.login}`], { queryParams: { redirectTo: state.url } });
};
