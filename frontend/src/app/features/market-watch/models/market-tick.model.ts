/**
 * The assumed shape of a `'market'`-category `RealtimeEventEnvelope.payload`
 * — documented, not verified, since no backend WebSocket bridge exists
 * yet (see `core/realtime/README.md`'s "Current backend reality" and this
 * feature's own README). Field names mirror the REST instrument/scanner
 * responses' snake_case convention since that's this backend's one
 * established wire convention; the real shape may differ once a feed
 * exists, and `isMarketTickPayload`/`toMarketTick` are the one place
 * that would need to change to adapt.
 */
export interface RawMarketTick {
  security_id: string;
  last_price?: number;
  volume?: number;
  oi?: number;
  bid?: number;
  ask?: number;
}

export interface MarketTick {
  securityId: string;
  lastPrice: number | null;
  volume: number | null;
  openInterest: number | null;
  bid: number | null;
  ask: number | null;
}

export function isMarketTickPayload(payload: unknown): payload is RawMarketTick {
  return typeof payload === 'object' && payload !== null && typeof (payload as RawMarketTick).security_id === 'string';
}

export function toMarketTick(raw: RawMarketTick): MarketTick {
  return {
    securityId: raw.security_id,
    lastPrice: raw.last_price ?? null,
    volume: raw.volume ?? null,
    openInterest: raw.oi ?? null,
    bid: raw.bid ?? null,
    ask: raw.ask ?? null,
  };
}
