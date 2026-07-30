/**
 * What TokenService persists. `refreshToken` and `expiresAt` are both
 * optional — a backend that issues an access token only (no refresh
 * token, no expiry claim) is a valid shape too; TokenService degrades
 * gracefully (e.g. `isExpired()` returns `false` when `expiresAt` is
 * unknown, since there's nothing to compare against).
 */
export interface AuthTokens {
  accessToken: string;
  refreshToken?: string;
  /** Epoch milliseconds. Derived from the access token's JWT `exp` claim when present, otherwise from the login response's `expiresIn`. */
  expiresAt?: number;
}
