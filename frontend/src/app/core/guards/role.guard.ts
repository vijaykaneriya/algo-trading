import type { CanActivateFn } from '@angular/router';
import { inject } from '@angular/core';
import { Router } from '@angular/router';
import { AuthService } from '@core/auth/auth.service';
import { AuthorizationService } from '@core/auth/authorization.service';
import { APP_ROUTES } from '@core/constants/routes.constants';
import type { Role } from '@core/models/role.model';

/**
 * Guard factory — `canActivate: [roleGuard('administrator', 'risk-manager')]`
 * requires ANY one of the given roles (a route commonly needs to be
 * reachable by more than one role tier; use AuthorizationService.hasAllRoles()
 * directly in a component for the rarer "needs every one of these" case).
 * An unauthenticated user is sent to `/login` (same as authGuard); an
 * authenticated user missing every required role is sent to `/403`, not
 * silently denied — the user needs to see *why* nothing rendered.
 */
export function roleGuard(...roles: readonly Role[]): CanActivateFn {
  return (_route, state) => {
    const auth = inject(AuthService);
    const authz = inject(AuthorizationService);
    const router = inject(Router);

    if (!auth.isAuthenticated()) {
      return router.createUrlTree([`/${APP_ROUTES.login}`], { queryParams: { redirectTo: state.url } });
    }

    return authz.hasAnyRole(roles) ? true : router.createUrlTree([`/${APP_ROUTES.forbidden}`]);
  };
}
