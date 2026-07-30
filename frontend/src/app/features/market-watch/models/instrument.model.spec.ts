import { enrichWithCandidate, toInstrument } from '@features/market-watch/models/instrument.model';
import type { RawCandidateInstrument, RawInstrumentMetadata } from '@features/market-watch/models/instrument.model';

const RAW_INSTRUMENT: RawInstrumentMetadata = {
  exchange: 'NSE_FO',
  underlying: 'NIFTY',
  expiry: '2026-08-27',
  strike: 24000,
  option_type: 'CE',
  trading_symbol: 'NIFTY-Aug2026-24000-CE',
  security_id: '12345',
  lot_size: 75,
  tick_size: 0.05,
  status: 'ACTIVE',
  subscription_status: 'SUBSCRIBED',
  last_updated: '2026-07-20T10:00:00Z',
  last_price: 150.5,
};

const RAW_CANDIDATE: RawCandidateInstrument = {
  trading_symbol: 'NIFTY-Aug2026-24000-CE',
  security_id: '12345',
  strike: 24000,
  option_type: 'CE',
  expiry: '2026-08-27',
  status: 'ACTIVE',
  ltp: 152.25,
  volume: 10000,
  bid: 152,
  ask: 152.5,
  oi: 50000,
  liquidity_score: 0.9,
  scanner_score: 0.75,
  validation_status: 'ACCEPTED',
  accepted_filters: ['liquidity'],
  rejected_filters: [],
  timestamp: '2026-07-20T10:01:00Z',
};

describe('toInstrument', () => {
  it('maps every backend field to the normalized shape, using security_id as the key', () => {
    const instrument = toInstrument(RAW_INSTRUMENT);

    expect(instrument.key).toBe('12345');
    expect(instrument.securityId).toBe('12345');
    expect(instrument.exchange).toBe('NSE_FO');
    expect(instrument.tradingSymbol).toBe('NIFTY-Aug2026-24000-CE');
    expect(instrument.optionType).toBe('CE');
    expect(instrument.lotSize).toBe(75);
    expect(instrument.tickSize).toBe(0.05);
    expect(instrument.status).toBe('active');
    expect(instrument.subscribed).toBe(true);
    expect(instrument.lastPrice).toBe(150.5);
    expect(instrument.expiry).toEqual(new Date('2026-08-27'));
  });

  it('never fabricates fields the backend does not provide (OHLC, prev close, 52w high/low, change)', () => {
    const instrument = toInstrument(RAW_INSTRUMENT);

    expect(instrument.open).toBeNull();
    expect(instrument.high).toBeNull();
    expect(instrument.low).toBeNull();
    expect(instrument.close).toBeNull();
    expect(instrument.previousClose).toBeNull();
    expect(instrument.change).toBeNull();
    expect(instrument.changePercent).toBeNull();
    expect(instrument.fiftyTwoWeekHigh).toBeNull();
    expect(instrument.fiftyTwoWeekLow).toBeNull();
    expect(instrument.volume).toBeNull();
    expect(instrument.openInterest).toBeNull();
  });

  it('maps INACTIVE/EXPIRED statuses and an unsubscribed flag correctly', () => {
    expect(toInstrument({ ...RAW_INSTRUMENT, status: 'INACTIVE' }).status).toBe('inactive');
    expect(toInstrument({ ...RAW_INSTRUMENT, status: 'EXPIRED' }).status).toBe('expired');
    expect(toInstrument({ ...RAW_INSTRUMENT, subscription_status: 'UNSUBSCRIBED' }).subscribed).toBe(false);
  });
});

describe('enrichWithCandidate', () => {
  it('overlays volume/OI/bid/ask/liquidity from a matching scanner candidate', () => {
    const instrument = toInstrument(RAW_INSTRUMENT);
    const enriched = enrichWithCandidate(instrument, RAW_CANDIDATE);

    expect(enriched.volume).toBe(10000);
    expect(enriched.openInterest).toBe(50000);
    expect(enriched.bid).toBe(152);
    expect(enriched.ask).toBe(152.5);
    expect(enriched.liquidityScore).toBe(0.9);
    expect(enriched.lastPrice).toBe(152.25); // candidate's fresher ltp wins
  });

  it('falls back to the existing lastPrice when the candidate has no ltp', () => {
    const instrument = toInstrument(RAW_INSTRUMENT);
    const enriched = enrichWithCandidate(instrument, { ...RAW_CANDIDATE, ltp: null });

    expect(enriched.lastPrice).toBe(150.5);
  });

  it('leaves fields the instrument already had untouched (key, symbol, lot size, etc.)', () => {
    const instrument = toInstrument(RAW_INSTRUMENT);
    const enriched = enrichWithCandidate(instrument, RAW_CANDIDATE);

    expect(enriched.key).toBe(instrument.key);
    expect(enriched.tradingSymbol).toBe(instrument.tradingSymbol);
    expect(enriched.lotSize).toBe(instrument.lotSize);
  });
});
