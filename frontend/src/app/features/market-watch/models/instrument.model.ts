/**
 * `GET instrument/watchlist` — the Instrument Selection Engine's current
 * option chain, one entry per contract. Verified against
 * `backend/src/api/v1/schemas/instrument.py::InstrumentMetadataResponse`.
 * Scoped to one configured underlying (NIFTY options as of this step) —
 * not a general equity/index catalogue; see this feature's README.
 */
export interface RawInstrumentMetadata {
  exchange: string;
  underlying: string;
  expiry: string;
  strike: number;
  option_type: 'CE' | 'PE';
  trading_symbol: string;
  security_id: string;
  lot_size: number;
  tick_size: number;
  status: 'ACTIVE' | 'INACTIVE' | 'EXPIRED';
  subscription_status: 'SUBSCRIBED' | 'UNSUBSCRIBED';
  last_updated: string;
  last_price: number | null;
}

export interface RawWatchlistResponse {
  underlying: string;
  expiry: string | null;
  atm_strike: number | null;
  count: number;
  instruments: RawInstrumentMetadata[];
}

/**
 * `GET scanner/candidates` — richer, live-tick fields for the subset of
 * instruments that passed the scanner's filters. Verified against
 * `backend/src/api/v1/schemas/scanner.py::CandidateInstrumentResponse`.
 * Used only to *enrich* an already-known instrument (by `security_id`)
 * with volume/OI/bid/ask — never the primary source, since it's a
 * filtered subset, not the full universe.
 */
export interface RawCandidateInstrument {
  trading_symbol: string;
  security_id: string;
  strike: number;
  option_type: 'CE' | 'PE';
  expiry: string;
  status: 'ACTIVE' | 'INACTIVE' | 'EXPIRED';
  ltp: number | null;
  volume: number | null;
  bid: number | null;
  ask: number | null;
  oi: number | null;
  liquidity_score: number;
  scanner_score: number;
  validation_status: 'ACCEPTED' | 'REJECTED';
  accepted_filters: string[];
  rejected_filters: string[];
  timestamp: string | null;
}

export interface RawCandidatesResponse {
  count: number;
  candidates: RawCandidateInstrument[];
}

export type InstrumentStatus = 'active' | 'inactive' | 'expired';
export type OptionType = 'CE' | 'PE';

/**
 * This app's normalized instrument shape — every field a real backend
 * genuinely provides today is populated; every field the spec's
 * "professional terminal" list asks for that no endpoint currently
 * supplies (OHLC, previous close, 52-week high/low, change/change%)
 * stays `null` rather than being fabricated. See README's "Known data
 * gaps" section. `key` (== `securityId`) is the one stable identity used
 * everywhere — watchlists, favorites, recently-viewed, realtime
 * subscriptions — matching the backend's own "security_id is
 * authoritative" convention.
 */
export interface Instrument {
  key: string;
  securityId: string;
  exchange: string;
  underlying: string;
  tradingSymbol: string;
  expiry: Date | null;
  strike: number | null;
  optionType: OptionType | null;
  lotSize: number;
  tickSize: number;
  status: InstrumentStatus;
  subscribed: boolean;
  lastUpdated: Date;

  lastPrice: number | null;
  volume: number | null;
  openInterest: number | null;
  bid: number | null;
  ask: number | null;
  liquidityScore: number | null;

  // Not available from any current backend endpoint — never fabricated.
  open: number | null;
  high: number | null;
  low: number | null;
  close: number | null;
  previousClose: number | null;
  change: number | null;
  changePercent: number | null;
  fiftyTwoWeekHigh: number | null;
  fiftyTwoWeekLow: number | null;
}

function toInstrumentStatus(status: RawInstrumentMetadata['status']): InstrumentStatus {
  switch (status) {
    case 'ACTIVE':
      return 'active';
    case 'INACTIVE':
      return 'inactive';
    case 'EXPIRED':
      return 'expired';
  }
}

export function toInstrument(raw: RawInstrumentMetadata): Instrument {
  return {
    key: raw.security_id,
    securityId: raw.security_id,
    exchange: raw.exchange,
    underlying: raw.underlying,
    tradingSymbol: raw.trading_symbol,
    expiry: raw.expiry ? new Date(raw.expiry) : null,
    strike: raw.strike,
    optionType: raw.option_type,
    lotSize: raw.lot_size,
    tickSize: raw.tick_size,
    status: toInstrumentStatus(raw.status),
    subscribed: raw.subscription_status === 'SUBSCRIBED',
    lastUpdated: new Date(raw.last_updated),
    lastPrice: raw.last_price,
    volume: null,
    openInterest: null,
    bid: null,
    ask: null,
    liquidityScore: null,
    open: null,
    high: null,
    low: null,
    close: null,
    previousClose: null,
    change: null,
    changePercent: null,
    fiftyTwoWeekHigh: null,
    fiftyTwoWeekLow: null,
  };
}

/** Merges scanner-candidate fields onto an already-mapped instrument, keyed by `security_id` — only overwrites what the candidate genuinely provides. */
export function enrichWithCandidate(instrument: Instrument, candidate: RawCandidateInstrument): Instrument {
  return {
    ...instrument,
    lastPrice: candidate.ltp ?? instrument.lastPrice,
    volume: candidate.volume,
    openInterest: candidate.oi,
    bid: candidate.bid,
    ask: candidate.ask,
    liquidityScore: candidate.liquidity_score,
  };
}
