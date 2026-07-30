/**
 * A permission is an opaque string (e.g. `'reports:view'`,
 * `'settings:manage'`) — deliberately not a closed union. This step
 * defines the *mechanism* (AuthorizationService.hasPermission(), the
 * permissionGuard) only; it ships no business permission names of its
 * own. A later feature module defines its own permission strings and
 * checks them through that same mechanism — core/auth never needs to
 * change when a new one is added.
 */
export type Permission = string;
