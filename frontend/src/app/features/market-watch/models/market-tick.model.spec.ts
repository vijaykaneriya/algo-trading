import { isMarketTickPayload, toMarketTick } from '@features/market-watch/models/market-tick.model';

describe('isMarketTickPayload', () => {
  it('accepts an object with a string security_id', () => {
    expect(isMarketTickPayload({ security_id: '123', last_price: 100 })).toBe(true);
  });

  it('rejects null, non-objects, and objects missing security_id', () => {
    expect(isMarketTickPayload(null)).toBe(false);
    expect(isMarketTickPayload('123')).toBe(false);
    expect(isMarketTickPayload(42)).toBe(false);
    expect(isMarketTickPayload({ last_price: 100 })).toBe(false);
    expect(isMarketTickPayload({ security_id: 123 })).toBe(false); // number, not string
  });
});

describe('toMarketTick', () => {
  it('maps every provided field', () => {
    const tick = toMarketTick({ security_id: '123', last_price: 100, volume: 500, oi: 20, bid: 99, ask: 101 });
    expect(tick).toEqual({ securityId: '123', lastPrice: 100, volume: 500, openInterest: 20, bid: 99, ask: 101 });
  });

  it('defaults every optional field to null when absent', () => {
    const tick = toMarketTick({ security_id: '123' });
    expect(tick).toEqual({ securityId: '123', lastPrice: null, volume: null, openInterest: null, bid: null, ask: null });
  });
});
