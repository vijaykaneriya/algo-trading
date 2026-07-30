/**
 * IndexUnderlying — one entry from `GET /instrument/underlyings`
 * (Enterprise Instrument Selection Framework). Server-driven on purpose:
 * adding a 7th supported index is a backend-only change, never a
 * frontend one — see `IndexUnderlyingRegistry` (backend).
 */

export interface RawIndexUnderlying {
  code: string;
  display_name: string;
}

export interface IndexUnderlying {
  code: string;
  displayName: string;
}

export function toIndexUnderlying(raw: RawIndexUnderlying): IndexUnderlying {
  return { code: raw.code, displayName: raw.display_name };
}
