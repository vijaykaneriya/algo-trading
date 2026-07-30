import type { Role } from '@core/models/role.model';
import type { Permission } from '@core/models/permission.model';

/**
 * The authenticated user, as UserContextService holds it. Deliberately
 * minimal — no trading/business fields. `preferences` is an open bag
 * (not typed further here) so a future settings feature can read/write
 * its own keys without this model changing.
 */
export interface AuthUser {
  id: string;
  username: string;
  email: string;
  displayName: string;
  roles: Role[];
  permissions: Permission[];
  preferences: Record<string, unknown>;
}

/**
 * The user shape as the backend sends it over the wire — both
 * `POST auth/login` and `GET auth/me` return this. snake_case, matching
 * the real backend's `UserResponse` schema (`backend/src/api/v1/schemas/auth.py`)
 * exactly — confirmed against a live server, not assumed (see
 * AuthService's docstring). The backend has no permissions/preferences
 * concept yet (Step 15 ships a role foundation only) — both stay
 * optional here and default to empty in `toAuthUser()` rather than the
 * type lying about what the wire actually sends today.
 */
export interface RawAuthUser {
  id: string;
  username: string;
  email: string;
  display_name: string;
  roles?: string[];
  permissions?: string[];
  preferences?: Record<string, unknown>;
}
