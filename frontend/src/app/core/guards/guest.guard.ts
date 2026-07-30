import type { CanActivateFn } from '@angular/router';
import { inject } from '@angular/core';
import { Router } from '@angular/router';
import { AuthService } from '@core/auth/auth.service';
import { APP_ROUTES } from '@core/constants/routes.constants';

/**
 * The inverse of authGuard — protects a route (the login page, and only
 * the login page today) from an ALREADY-authenticated user, sending
 * them into the app instead of showing them a login form again.
 */
export const guestGuard: CanActivateFn = () => {
  const auth = inject(AuthService);
  const router = inject(Router);

  if (!auth.isAuthenticated()) {
    return true;
  }

  // A single-element command with the full path built in first — NOT
  // ['/', APP_ROUTES.root] (two elements). Verified live: with root=''
  // that two-element form resolves to a broken/empty trailing segment
  // and lands on the 404 catch-all instead of '/'. `login`/`403` happen
  // to be non-empty so the two-element form "works" for them, but this
  // single-element form is correct for every APP_ROUTES value, empty or not.
  return router.createUrlTree([`/${APP_ROUTES.root}`]);
};
