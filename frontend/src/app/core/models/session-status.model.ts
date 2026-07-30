/**
 * SessionService's lifecycle state — a superset of "authenticated or
 * not" so the UI can distinguish "still checking" (app just started,
 * restoring a persisted session) from a settled answer, and distinguish
 * a session that expired from one that was never authenticated.
 */
export type SessionStatus = 'restoring' | 'authenticated' | 'unauthenticated' | 'expired';
