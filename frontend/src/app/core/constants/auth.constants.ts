/**
 * Authentication tuning values, centralized so nothing hardcodes a magic
 * number inline. `idleTimeoutMs`/`idleWarningMs` are foundation-only —
 * IdleSessionService computes state from them but nothing wires an
 * automatic logout yet (see that service's docstring).
 */
export const AUTH_CONSTANTS = {
  usernameMinLength: 3,
  usernameMaxLength: 100,
  passwordMinLength: 8,
  passwordMaxLength: 128,
  /** How long before a token's real expiry it's treated as already-expired, so a request doesn't get sent with a token that dies mid-flight. */
  tokenExpiryBufferMs: 30_000,
  /** Foundation only — see IdleSessionService. */
  idleTimeoutMs: 15 * 60_000,
  idleWarningMs: 60_000,
} as const;
