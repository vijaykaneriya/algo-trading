import type { RawAuthUser, AuthUser } from '@core/models/auth-user.model';
import type { Role } from '@core/models/role.model';

const KNOWN_ROLES: readonly Role[] = ['administrator', 'trader', 'risk-manager', 'viewer'];

function toRole(value: string): Role | null {
  return (KNOWN_ROLES as readonly string[]).includes(value) ? (value as Role) : null;
}

/**
 * The one place a wire-format user (`RawAuthUser`) becomes this app's
 * `AuthUser` — narrows `roles` to known values only (an unrecognized
 * role string from the backend is dropped, not trusted as-is, since a
 * typo'd/future role name should never silently grant nothing-checks-for
 * access) and permissions pass through as opaque strings (see
 * Permission model's docstring for why).
 */
export function toAuthUser(raw: RawAuthUser): AuthUser {
  return {
    id: raw.id,
    username: raw.username,
    email: raw.email,
    displayName: raw.display_name,
    roles: (raw.roles ?? []).map(toRole).filter((role): role is Role => role !== null),
    permissions: raw.permissions ?? [],
    preferences: raw.preferences ?? {},
  };
}
