import { TestBed } from '@angular/core/testing';
import { By } from '@angular/platform-browser';
import { provideRouter } from '@angular/router';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';

import { MarketWatchComponent } from '@features/market-watch/market-watch.component';
import { WatchlistService } from '@features/market-watch/services/watchlist.service';
import { InstrumentTableComponent } from '@features/market-watch/components/instrument-table/instrument-table.component';
import { WatchlistPanelComponent } from '@features/market-watch/components/watchlist-panel/watchlist-panel.component';
import { InstrumentDetailComponent } from '@features/market-watch/components/instrument-detail/instrument-detail.component';
import { SearchBarComponent } from '@features/market-watch/components/search-bar/search-bar.component';
import { DEFAULT_WATCHLIST_ID } from '@features/market-watch/models/watchlist.model';
import { WEBSOCKET_CTOR } from '@core/tokens/websocket.token';
import { FakeWebSocket } from '@core/realtime/testing/fake-websocket';
import { API_PATHS } from '@core/constants/api-paths.constants';
import { provideTestAppEnvironment } from '@core/testing/app-environment.testing';
import type { RawWatchlistResponse } from '@features/market-watch/models/instrument.model';

const WATCHLIST_RESPONSE: RawWatchlistResponse = {
  underlying: 'NIFTY',
  expiry: '2026-08-27',
  atm_strike: 24000,
  count: 2,
  instruments: [
    {
      exchange: 'NSE_FO',
      underlying: 'NIFTY',
      expiry: '2026-08-27',
      strike: 24000,
      option_type: 'CE',
      trading_symbol: 'NIFTY-24000-CE',
      security_id: '1',
      lot_size: 75,
      tick_size: 0.05,
      status: 'ACTIVE',
      subscription_status: 'SUBSCRIBED',
      last_updated: '2026-07-20T10:00:00Z',
      last_price: 150,
    },
    {
      exchange: 'NSE_FO',
      underlying: 'NIFTY',
      expiry: '2026-08-27',
      strike: 24000,
      option_type: 'PE',
      trading_symbol: 'NIFTY-24000-PE',
      security_id: '2',
      lot_size: 75,
      tick_size: 0.05,
      status: 'ACTIVE',
      subscription_status: 'SUBSCRIBED',
      last_updated: '2026-07-20T10:00:00Z',
      last_price: 90,
    },
  ],
};

function setup() {
  FakeWebSocket.instances = [];
  TestBed.configureTestingModule({
    imports: [MarketWatchComponent],
    providers: [
      provideTestAppEnvironment(),
      provideHttpClient(),
      provideHttpClientTesting(),
      provideRouter([]),
      { provide: WEBSOCKET_CTOR, useValue: FakeWebSocket },
    ],
  });
  const fixture = TestBed.createComponent(MarketWatchComponent);
  const httpMock = TestBed.inject(HttpTestingController);
  const watchlistService = TestBed.inject(WatchlistService);
  fixture.detectChanges(); // triggers ngOnInit -> refresh()
  return { fixture, httpMock, watchlistService };
}

function flushWithInstruments(httpMock: HttpTestingController): void {
  httpMock.expectOne((r) => r.url === API_PATHS.instrumentWatchlist).flush(WATCHLIST_RESPONSE);
  httpMock.expectOne((r) => r.url === API_PATHS.scannerCandidates).flush({ count: 0, candidates: [] });
  httpMock.expectOne((r) => r.url === API_PATHS.contextSession).flush({ session: 'MID_SESSION', trading_window: 'ALLOWED' });
}

function table(fixture: ReturnType<typeof setup>['fixture']): InstrumentTableComponent {
  return fixture.debugElement.query(By.directive(InstrumentTableComponent)).componentInstance;
}

function panel(fixture: ReturnType<typeof setup>['fixture']): WatchlistPanelComponent {
  return fixture.debugElement.query(By.directive(WatchlistPanelComponent)).componentInstance;
}

function detail(fixture: ReturnType<typeof setup>['fixture']): InstrumentDetailComponent {
  return fixture.debugElement.query(By.directive(InstrumentDetailComponent)).componentInstance;
}

function searchBar(fixture: ReturnType<typeof setup>['fixture']): SearchBarComponent {
  return fixture.debugElement.query(By.directive(SearchBarComponent)).componentInstance;
}

describe('MarketWatchComponent', () => {
  afterEach(() => {
    localStorage.clear();
    sessionStorage.clear();
  });

  it('ngOnInit triggers a refresh, and the loaded instruments reach the table', () => {
    const { fixture, httpMock } = setup();
    flushWithInstruments(httpMock);
    fixture.detectChanges();

    expect(table(fixture).instruments().map((i) => i.tradingSymbol)).toEqual(['NIFTY-24000-CE', 'NIFTY-24000-PE']);
  });

  it('selecting a row from the table sets selectedInstrument, reflected in the detail panel', () => {
    const { fixture, httpMock } = setup();
    flushWithInstruments(httpMock);
    fixture.detectChanges();

    table(fixture).rowSelected.emit('1');
    fixture.detectChanges();

    expect(detail(fixture).instrument()?.tradingSymbol).toBe('NIFTY-24000-CE');
  });

  it('toggling a favorite from the table is reflected in favoriteKeys read by both table and panel', () => {
    const { fixture, httpMock, watchlistService } = setup();
    flushWithInstruments(httpMock);
    fixture.detectChanges();

    table(fixture).favoriteToggled.emit('1');
    fixture.detectChanges();

    expect(watchlistService.isFavorite('1')).toBe(true);
    expect(table(fixture).favoriteKeys().has('1')).toBe(true);
    expect(panel(fixture).favoriteKeys().has('1')).toBe(true);
  });

  it('a search query from the search bar narrows the instrument table', () => {
    const { fixture, httpMock } = setup();
    flushWithInstruments(httpMock);
    fixture.detectChanges();

    searchBar(fixture).filtersChanged.emit({ query: 'CE', exchange: null, optionType: null });
    fixture.detectChanges();

    expect(table(fixture).instruments().map((i) => i.tradingSymbol)).toEqual(['NIFTY-24000-CE']);
  });

  it('selecting a watchlist from the panel narrows the table to just that watchlist\'s instruments', () => {
    const { fixture, httpMock, watchlistService } = setup();
    flushWithInstruments(httpMock);
    watchlistService.addInstrument(DEFAULT_WATCHLIST_ID, '2');
    fixture.detectChanges();

    panel(fixture).watchlistSelected.emit(DEFAULT_WATCHLIST_ID);
    fixture.detectChanges();

    expect(table(fixture).instruments().map((i) => i.key)).toEqual(['2']);

    panel(fixture).allInstrumentsSelected.emit();
    fixture.detectChanges();
    expect(table(fixture).instruments().length).toBe(2);
  });

  it('creating a watchlist from the panel is reflected via WatchlistService', () => {
    const { fixture, httpMock, watchlistService } = setup();
    flushWithInstruments(httpMock);
    fixture.detectChanges();

    panel(fixture).watchlistCreated.emit('My Options');
    fixture.detectChanges();

    expect(watchlistService.watchlists().some((w) => w.name === 'My Options')).toBe(true);
  });

  it('"Add to watchlist" from the detail panel adds the selected instrument to the default watchlist when no specific watchlist is active', () => {
    const { fixture, httpMock, watchlistService } = setup();
    flushWithInstruments(httpMock);
    fixture.detectChanges();

    table(fixture).rowSelected.emit('1');
    fixture.detectChanges();

    detail(fixture).addToWatchlist.emit();
    fixture.detectChanges();

    expect(watchlistService.watchlists().find((w) => w.id === DEFAULT_WATCHLIST_ID)?.instrumentKeys).toEqual(['1']);
  });

  it('"Remove from watchlist" removes the selected instrument from the active watchlist', () => {
    const { fixture, httpMock, watchlistService } = setup();
    flushWithInstruments(httpMock);
    watchlistService.addInstrument(DEFAULT_WATCHLIST_ID, '1');
    fixture.detectChanges();

    table(fixture).rowSelected.emit('1');
    fixture.detectChanges();

    detail(fixture).removeFromWatchlist.emit();
    fixture.detectChanges();

    expect(watchlistService.watchlists().find((w) => w.id === DEFAULT_WATCHLIST_ID)?.instrumentKeys).toEqual([]);
  });

  it('the manual refresh button re-triggers MarketWatchService.refresh()', () => {
    const { fixture, httpMock } = setup();
    flushWithInstruments(httpMock);
    fixture.detectChanges();

    const refreshButton: HTMLElement = fixture.nativeElement.querySelector('app-button button');
    refreshButton.click();

    flushWithInstruments(httpMock); // a second round of requests was fired
    expect(() => httpMock.verify()).not.toThrow();
  });
});
