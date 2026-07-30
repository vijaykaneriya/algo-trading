import { TestBed, fakeAsync, tick } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';

import { MarketWatchService } from '@features/market-watch/services/market-watch.service';
import { TokenService } from '@core/auth/token.service';
import { SessionService } from '@core/auth/session.service';
import { WEBSOCKET_CTOR } from '@core/tokens/websocket.token';
import { FakeWebSocket } from '@core/realtime/testing/fake-websocket';
import { API_PATHS } from '@core/constants/api-paths.constants';
import { provideTestAppEnvironment } from '@core/testing/app-environment.testing';
import type { RawCandidatesResponse, RawWatchlistResponse } from '@features/market-watch/models/instrument.model';

const WATCHLIST_RESPONSE: RawWatchlistResponse = {
  underlying: 'NIFTY',
  expiry: '2026-08-27',
  atm_strike: 24000,
  count: 1,
  instruments: [
    {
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
    },
  ],
};

const CANDIDATES_RESPONSE: RawCandidatesResponse = {
  count: 1,
  candidates: [
    {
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
      accepted_filters: [],
      rejected_filters: [],
      timestamp: '2026-07-20T10:01:00Z',
    },
  ],
};

function setup() {
  FakeWebSocket.instances = [];
  TestBed.configureTestingModule({
    providers: [
      provideTestAppEnvironment(),
      provideHttpClient(),
      provideHttpClientTesting(),
      provideRouter([]),
      { provide: WEBSOCKET_CTOR, useValue: FakeWebSocket },
      MarketWatchService,
    ],
  });
  const service = TestBed.inject(MarketWatchService);
  const httpMock = TestBed.inject(HttpTestingController);
  return { service, httpMock };
}

function flushWithDefaults(httpMock: HttpTestingController): void {
  httpMock.expectOne((r) => r.url === API_PATHS.instrumentWatchlist).flush(WATCHLIST_RESPONSE);
  httpMock.expectOne((r) => r.url === API_PATHS.scannerCandidates).flush(CANDIDATES_RESPONSE);
  httpMock.expectOne((r) => r.url === API_PATHS.contextSession).flush({ session: 'MID_SESSION', trading_window: 'ALLOWED' });
}

describe('MarketWatchService', () => {
  afterEach(() => {
    localStorage.clear();
    sessionStorage.clear();
  });

  it('starts empty, not loading', () => {
    const { service } = setup();
    expect(service.instruments()).toEqual([]);
    expect(service.session()).toBeNull();
    expect(service.loading()).toBe(false);
    expect(service.lastRefreshedAt()).toBeNull();
  });

  it('refresh() fetches all three sources and merges scanner-candidate fields into the matching instrument', () => {
    const { service, httpMock } = setup();

    service.refresh();
    expect(service.loading()).toBe(true);
    flushWithDefaults(httpMock);

    expect(service.loading()).toBe(false);
    expect(service.instrumentCount()).toBe(1);
    const instrument = service.instruments()[0];
    expect(instrument.tradingSymbol).toBe('NIFTY-Aug2026-24000-CE');
    expect(instrument.lastPrice).toBe(152.25); // candidate's fresher ltp
    expect(instrument.volume).toBe(10000);
    expect(instrument.openInterest).toBe(50000);
    expect(service.session()?.session).toBe('MID_SESSION');
    expect(service.failedSections().size).toBe(0);
    expect(service.lastRefreshedAt()).not.toBeNull();
  });

  it('a failing instrument/watchlist request marks "instruments" failed without crashing', () => {
    const { service, httpMock } = setup();

    service.refresh();
    httpMock.expectOne((r) => r.url === API_PATHS.instrumentWatchlist).flush('error', { status: 500, statusText: 'Server Error' });
    httpMock.expectOne((r) => r.url === API_PATHS.scannerCandidates).flush(CANDIDATES_RESPONSE);
    httpMock.expectOne((r) => r.url === API_PATHS.contextSession).flush({ session: null, trading_window: null });

    expect(service.failedSections().has('instruments')).toBe(true);
    expect(service.instruments()).toEqual([]);
  });

  it('a failing scanner/candidates request marks "candidates" failed but instruments still populate (enrichment skipped)', () => {
    const { service, httpMock } = setup();

    service.refresh();
    httpMock.expectOne((r) => r.url === API_PATHS.instrumentWatchlist).flush(WATCHLIST_RESPONSE);
    httpMock.expectOne((r) => r.url === API_PATHS.scannerCandidates).flush('error', { status: 500, statusText: 'Server Error' });
    httpMock.expectOne((r) => r.url === API_PATHS.contextSession).flush({ session: null, trading_window: null });

    expect(service.failedSections().has('candidates')).toBe(true);
    expect(service.instruments().length).toBe(1);
    expect(service.instruments()[0].lastPrice).toBe(150.5); // unenriched, from instrument/watchlist alone
    expect(service.instruments()[0].volume).toBeNull();
  });

  it('auto-refresh re-fetches on the configured interval, and ngOnDestroy stops it', fakeAsync(() => {
    const { service, httpMock } = setup();
    service.refreshIntervalMs.set(5000);
    TestBed.flushEffects();

    tick(5000);
    flushWithDefaults(httpMock);

    tick(5000);
    flushWithDefaults(httpMock);

    service.ngOnDestroy();
    tick(10000);
    expect(() => httpMock.verify()).not.toThrow(); // no further requests after destroy
  }));

  it('merges a live "market" tick (once a feed exists) into the matching instrument by security_id', () => {
    const { service, httpMock } = setup();
    const tokens = TestBed.inject(TokenService);
    const session = TestBed.inject(SessionService);

    service.refresh();
    flushWithDefaults(httpMock);

    tokens.setTokens({ accessToken: 'access-123' }, true);
    session.activate();
    TestBed.flushEffects();
    const socket = FakeWebSocket.instances[FakeWebSocket.instances.length - 1];
    socket.simulateOpen();

    socket.simulateMessage(
      JSON.stringify({ category: 'market', type: 'tick', payload: { security_id: '12345', last_price: 999, volume: 42 } }),
    );

    const instrument = service.instruments()[0];
    expect(instrument.lastPrice).toBe(999);
    expect(instrument.volume).toBe(42);
    // Untouched fields survive the merge.
    expect(instrument.tradingSymbol).toBe('NIFTY-Aug2026-24000-CE');
  });

  it('a live tick for an unknown security_id is ignored, not appended as a new row', () => {
    const { service, httpMock } = setup();
    const tokens = TestBed.inject(TokenService);
    const session = TestBed.inject(SessionService);

    service.refresh();
    flushWithDefaults(httpMock);

    tokens.setTokens({ accessToken: 'access-123' }, true);
    session.activate();
    TestBed.flushEffects();
    const socket = FakeWebSocket.instances[FakeWebSocket.instances.length - 1];
    socket.simulateOpen();
    socket.simulateMessage(JSON.stringify({ category: 'market', type: 'tick', payload: { security_id: 'unknown', last_price: 1 } }));

    expect(service.instrumentCount()).toBe(1);
  });
});
