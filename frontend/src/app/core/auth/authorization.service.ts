import { Injectable, inject } from '@angular/core';
import { UserContextService } from '@core/auth/user-context.service';
import type { Role } from '@core/models/role.model';
import type { Permission } from '@core/models/permission.model';

/**
 * The one place a role/permission check happens — a route guard, a
 * structural directive (`*ngIf="authz.hasPermission('...')"`, once one
 * exists), and a component method should all call through here rather
 * than reading `UserContextService.roles()`/`permissions()` and
 * checking `.includes()` themselves, so the check logic (case
 * sensitivity, "any vs. all") only lives in one place.
 *
 * Deliberately has no knowledge of what any specific role/permission
 * *means* — see Permission model's docstring. A feature module decides
 * which permission string gates which of its own routes/buttons; this
 * service only answers "does the current user have X".
 */
@Injectable({ providedIn: 'root' })
export class AuthorizationService {
  private readonly userContext = inject(UserContextService);

  hasRole(role: Role): boolean {
    return this.userContext.roles().includes(role);
  }

  hasAnyRole(roles: readonly Role[]): boolean {
    return roles.some((role) => this.hasRole(role));
  }

  hasAllRoles(roles: readonly Role[]): boolean {
    return roles.every((role) => this.hasRole(role));
  }

  hasPermission(permission: Permission): boolean {
    return this.userContext.permissions().includes(permission);
  }

  hasAnyPermission(permissions: readonly Permission[]): boolean {
    return permissions.some((permission) => this.hasPermission(permission));
  }

  hasAllPermissions(permissions: readonly Permission[]): boolean {
    return permissions.every((permission) => this.hasPermission(permission));
  }
}
