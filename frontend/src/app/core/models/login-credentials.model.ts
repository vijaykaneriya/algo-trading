import type { RawAuthUser } from '@core/models/auth-user.model';

/** LoginComponent's form value, passed to AuthService.login(). */
export interface LoginCredentials {
  usernameOrEmail: string;
  password: string;
  rememberMe: boolean;
}

/**
 * `POST auth/login`'s actual response shape — snake_case, matching this
 * backend's platform-wide JSON convention (every schema in
 * `backend/src/api/v1/schemas/*.py` uses snake_case field names
 * verbatim, no camelCase alias generator anywhere), NOT typical
 * JS/Angular camelCase. Confirmed against the real backend, not assumed
 * — see AuthService's docstring for how this was caught.
 */
export interface LoginResponse {
  access_token: string;
  refresh_token?: string;
  token_type: string;
  /** Seconds until the access token expires. */
  expires_in: number;
  user: RawAuthUser;
}
