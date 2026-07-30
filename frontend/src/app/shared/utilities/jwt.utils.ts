/**
 * Decodes a JWT's payload claims WITHOUT verifying its signature — the
 * frontend must never be the thing that trusts a token's authenticity
 * (the backend already re-validates it on every request); this only
 * reads the `exp` claim for UX purposes (e.g. proactively treating a
 * token as expired before firing a request that would 401 anyway).
 * Returns `null` for anything that isn't a 3-part JWT or isn't valid
 * JSON once decoded, rather than throwing — a malformed/opaque token is
 * a normal, expected input here, not an exceptional one.
 */
export function decodeJwtPayload<T = Record<string, unknown>>(token: string): T | null {
  const parts = token.split('.');
  if (parts.length !== 3) {
    return null;
  }
  try {
    const base64 = parts[1].replace(/-/g, '+').replace(/_/g, '/');
    const padded = base64.padEnd(base64.length + ((4 - (base64.length % 4)) % 4), '=');
    const json = decodeURIComponent(
      atob(padded)
        .split('')
        .map((c) => '%' + c.charCodeAt(0).toString(16).padStart(2, '0'))
        .join(''),
    );
    return JSON.parse(json) as T;
  } catch {
    return null;
  }
}

/** Epoch milliseconds a JWT's `exp` claim (seconds) points to, or `null` if the token has none / isn't decodable. */
export function jwtExpiryMs(token: string): number | null {
  const payload = decodeJwtPayload<{ exp?: number }>(token);
  return typeof payload?.exp === 'number' ? payload.exp * 1000 : null;
}
