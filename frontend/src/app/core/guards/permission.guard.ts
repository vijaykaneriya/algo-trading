import type { CanActivateFn } from '@angular/router';
import { inject } from '@angular/core';
import { Router } from '@angular/router';
import { AuthService } from '@core/auth/auth.service';
import { AuthorizationService } from '@core/auth/authorization.service';
import { APP_ROUTES } from '@core/constants/routes.constants';
import type { Permission } from '@core/models/permission.model';

/**
 * Guard factory — `canActivate: [permissionGuard('reports:view')]`
 * requires ALL of the given permissions (a route can legitimately need
 * more than one simultaneous capability; use
 * AuthorizationService.hasAnyPermission() directly in a component for
 * an "any one of these" check). Ships no permission names of its own —
 * see the Permission model's docstring.
 */
export function permissionGuard(...permissions: readonly Permission[]): CanActivateFn {
  return (_route, state) => {
    const auth = inject(AuthService);
    const authz = inject(AuthorizationService);
    const router = inject(Router);

    if (!auth.isAuthenticated()) {
      return router.createUrlTree([`/${APP_ROUTES.login}`], { queryParams: { redirectTo: state.url } });
    }

    return authz.hasAllPermissions(permissions) ? true : router.createUrlTree([`/${APP_ROUTES.forbidden}`]);
  };
}
