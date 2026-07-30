/**
 * Foundation role set — deliberately generic (access-level roles, not
 * trading concepts). A future backend is the actual source of truth for
 * a user's roles; this union only needs to grow if the frontend itself
 * introduces a new access tier, not for every new business feature.
 */
export type Role = 'administrator' | 'trader' | 'risk-manager' | 'viewer';
