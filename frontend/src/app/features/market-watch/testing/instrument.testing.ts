import type { Instrument } from '@features/market-watch/models/instrument.model';

/** Shared fixture builder for tests — every field defaults to a plausible value; pass `overrides` for what a specific test cares about. */
export function buildInstrument(overrides: Partial<Instrument> = {}): Instrument {
  return {
    key: '1',
    securityId: '1',
    exchange: 'NSE_FO',
    underlying: 'NIFTY',
    tradingSymbol: 'NIFTY-CE',
    expiry: null,
    strike: null,
    optionType: null,
    lotSize: 75,
    tickSize: 0.05,
    status: 'active',
    subscribed: true,
    lastUpdated: new Date('2026-07-20T10:00:00Z'),
    lastPrice: 150.5,
    volume: 1000,
    openInterest: 500,
    bid: 150,
    ask: 151,
    liquidityScore: 0.8,
    open: null,
    high: null,
    low: null,
    close: null,
    previousClose: null,
    change: null,
    changePercent: null,
    fiftyTwoWeekHigh: null,
    fiftyTwoWeekLow: null,
    ...overrides,
  };
}
