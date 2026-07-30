import { TestBed, fakeAsync, tick } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';

import { DashboardService } from '@features/dashboard/services/dashboard.service';
import { API_PATHS } from '@core/constants/api-paths.constants';
import { provideTestAppEnvironment } from '@core/testing/app-environment.testing';
import type { BrokerOrder } from '@features/dashboard/models/broker.model';

const ALL_PATHS: string[] = [
  API_PATHS.orchestratorStatus,
  API_PATHS.orchestratorHealth,
  API_PATHS.marketStatus,
  API_PATHS.contextSession,
  API_PATHS.brokerWallet,
  API_PATHS.brokerPnl,
  API_PATHS.brokerMode,
  API_PATHS.brokerOpenPositions,
  API_PATHS.tradeOpen,
  API_PATHS.brokerOrders,
];

function order(overrides: Partial<BrokerOrder>): BrokerOrder {
  return {
    order_id: '1',
    symbol: 'NIFTY',
    side: 'BUY',
    order_type: 'MARKET',
    quantity: 75,
    strategy_name: 'test',
    status: 'PENDING',
    created_at: new Date().toISOString(),
    limit_price: null,
    filled_price: null,
    filled_quantity: null,
    filled_at: null,
    rejection_reason: null,
    ...overrides,
  };
}

describe('DashboardService', () => {
  let service: DashboardService;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideTestAppEnvironment(), provideHttpClient(), provideHttpClientTesting(), DashboardService],
    });
    service = TestBed.inject(DashboardService);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpMock.verify();
  });

  /** Flushes every request refresh() fires, in whatever order they arrive, with an empty/neutral success body each. */
  function flushAllWithDefaults(): void {
    for (const path of ALL_PATHS) {
      const req = httpMock.expectOne((r) => r.url === path);
      if (path === API_PATHS.orchestratorStatus) {
        req.flush({ state: 'RUNNING', session_state: 'TRADING_ACTIVE', trading_enabled: true });
      } else if (path === API_PATHS.orchestratorHealth) {
        req.flush({
          healthy: true,
          broker_connected: true,
          market_data_connected: true,
          database_healthy: true,
          monitors: { instrument: true, scanner: true, context: true, order: true, trade: true, decision: true },
          checked_at: new Date().toISOString(),
        });
      } else if (path === API_PATHS.marketStatus) {
        req.flush({ state: 'CONNECTED', subscriptions: {} });
      } else if (path === API_PATHS.contextSession) {
        req.flush({ session: 'MID_SESSION', trading_window: 'ALLOWED' });
      } else if (path === API_PATHS.brokerWallet) {
        req.flush({
          initial_capital: 100000,
          current_balance: 100000,
          available_margin: 80000,
          blocked_margin: 20000,
          realised_profit: 0,
          unrealised_profit: 0,
          total_charges: 0,
          net_worth: 100000,
        });
      } else if (path === API_PATHS.brokerPnl) {
        req.flush({
          realised_pnl: 0,
          unrealised_pnl: 0,
          total_charges: 0,
          net_pnl: 0,
          trade_count: 0,
          winning_trades: 0,
          losing_trades: 0,
          win_rate_percent: 0,
        });
      } else if (path === API_PATHS.brokerMode) {
        req.flush({ status: 'ok', is_active: true, mode: 'PAPER' });
      } else {
        req.flush([]);
      }
    }
    httpMock.expectOne((r) => r.url === API_PATHS.tradesHistory).flush([]);
    httpMock.expectOne((r) => r.url === API_PATHS.ordersHistory).flush([]);
    httpMock.expectOne((r) => r.url === API_PATHS.auditLogs).flush([]);
  }

  it('starts with empty/neutral defaults and not loading', () => {
    expect(service.orchestratorStatus()).toBeNull();
    expect(service.wallet()).toBeNull();
    expect(service.recentTrades()).toEqual([]);
    expect(service.loading()).toBe(false);
    expect(service.lastRefreshedAt()).toBeNull();
  });

  it('refresh() sets loading=true immediately and false once every request settles', () => {
    service.refresh();
    expect(service.loading()).toBe(true);
    flushAllWithDefaults();
    expect(service.loading()).toBe(false);
  });

  it('refresh() populates every section signal from its response and records lastRefreshedAt', () => {
    service.refresh();
    flushAllWithDefaults();

    expect(service.orchestratorStatus()?.state).toBe('RUNNING');
    expect(service.orchestratorHealth()?.healthy).toBe(true);
    expect(service.marketStatus()?.state).toBe('CONNECTED');
    expect(service.tradingSession()?.session).toBe('MID_SESSION');
    expect(service.wallet()?.available_margin).toBe(80000);
    expect(service.pnl()?.net_pnl).toBe(0);
    expect(service.brokerMode()?.mode).toBe('PAPER');
    expect(service.lastRefreshedAt()).not.toBeNull();
    expect(service.failedSections().size).toBe(0);
  });

  it('a failing section is recorded in failedSections without blocking the others from loading', () => {
    service.refresh();

    for (const path of ALL_PATHS) {
      const req = httpMock.expectOne((r) => r.url === path);
      if (path === API_PATHS.brokerWallet) {
        req.flush('boom', { status: 500, statusText: 'Internal Server Error' });
      } else if (path === API_PATHS.orchestratorStatus) {
        req.flush({ state: 'RUNNING', session_state: null, trading_enabled: true });
      } else {
        req.flush(path === API_PATHS.orchestratorHealth
          ? { healthy: true, broker_connected: true, market_data_connected: true, database_healthy: true, monitors: {}, checked_at: '' }
          : path === API_PATHS.marketStatus
            ? { state: 'CONNECTED', subscriptions: {} }
            : path === API_PATHS.contextSession
              ? { session: 'MORNING', trading_window: 'ALLOWED' }
              : path === API_PATHS.brokerPnl
                ? { realised_pnl: 0, unrealised_pnl: 0, total_charges: 0, net_pnl: 0, trade_count: 0, winning_trades: 0, losing_trades: 0, win_rate_percent: 0 }
                : []);
      }
    }
    httpMock.expectOne((r) => r.url === API_PATHS.tradesHistory).flush([]);
    httpMock.expectOne((r) => r.url === API_PATHS.ordersHistory).flush([]);
    httpMock.expectOne((r) => r.url === API_PATHS.auditLogs).flush([]);

    expect(service.failedSections().has('wallet')).toBe(true);
    expect(service.wallet()).toBeNull(); // stayed at its default — never cleared by the failure
    expect(service.orchestratorStatus()?.state).toBe('RUNNING'); // unaffected by wallet's failure
    expect(service.loading()).toBe(false);
  });

  it('a failed refresh keeps the previous good value instead of clearing it', () => {
    service.refresh();
    flushAllWithDefaults();
    expect(service.wallet()?.available_margin).toBe(80000);

    service.refresh();
    for (const path of ALL_PATHS) {
      const req = httpMock.expectOne((r) => r.url === path);
      if (path === API_PATHS.brokerWallet) {
        req.flush('boom', { status: 500, statusText: 'Internal Server Error' });
      } else {
        req.flush(path === API_PATHS.orchestratorStatus ? { state: 'RUNNING', session_state: null, trading_enabled: true } : []);
      }
    }
    httpMock.expectOne((r) => r.url === API_PATHS.tradesHistory).flush([]);
    httpMock.expectOne((r) => r.url === API_PATHS.ordersHistory).flush([]);
    httpMock.expectOne((r) => r.url === API_PATHS.auditLogs).flush([]);

    expect(service.wallet()?.available_margin).toBe(80000); // still the last known-good value
  });

  describe('order status buckets', () => {
    it('buckets orders into pending/rejected/completed by status', () => {
      service.refresh();
      for (const path of ALL_PATHS) {
        const req = httpMock.expectOne((r) => r.url === path);
        if (path === API_PATHS.brokerOrders) {
          req.flush([
            order({ order_id: '1', status: 'PENDING' }),
            order({ order_id: '2', status: 'SUBMITTED' }),
            order({ order_id: '3', status: 'ACCEPTED' }),
            order({ order_id: '4', status: 'REJECTED' }),
            order({ order_id: '5', status: 'FAILED' }),
            order({ order_id: '6', status: 'FILLED' }),
            order({ order_id: '7', status: 'FILLED' }),
            order({ order_id: '8', status: 'CANCELLED' }),
          ]);
        } else {
          req.flush(path === API_PATHS.orchestratorStatus ? { state: 'RUNNING', session_state: null, trading_enabled: true } : []);
        }
      }
      httpMock.expectOne((r) => r.url === API_PATHS.tradesHistory).flush([]);
      httpMock.expectOne((r) => r.url === API_PATHS.ordersHistory).flush([]);
      httpMock.expectOne((r) => r.url === API_PATHS.auditLogs).flush([]);

      expect(service.pendingOrdersCount()).toBe(3);
      expect(service.rejectedOrdersCount()).toBe(2);
      expect(service.completedOrdersCount()).toBe(2);
    });
  });

  describe('pauseTrading / resumeTrading', () => {
    it('pauseTrading() updates orchestratorStatus on success', (done) => {
      service.pauseTrading().subscribe((status) => {
        expect(status.state).toBe('PAUSED');
        expect(service.orchestratorStatus()?.state).toBe('PAUSED');
        done();
      });
      httpMock.expectOne((r) => r.url === API_PATHS.orchestratorPause).flush({ state: 'PAUSED', session_state: null, trading_enabled: false });
      // finalize() (which clears pauseResumeLoading) runs as part of the
      // subscription's teardown, AFTER the subscribe() next callback
      // above — checked here, once flush()'s synchronous delivery has
      // fully unwound (see AuthService.spec.ts for the same pattern).
      expect(service.pauseResumeLoading()).toBe(false);
    });

    it('resumeTrading() updates orchestratorStatus on success', (done) => {
      service.resumeTrading().subscribe((status) => {
        expect(status.state).toBe('RUNNING');
        done();
      });
      httpMock.expectOne((r) => r.url === API_PATHS.orchestratorResume).flush({ state: 'RUNNING', session_state: null, trading_enabled: true });
    });

    it('pauseTrading() propagates a failure and still clears pauseResumeLoading', (done) => {
      service.pauseTrading().subscribe({
        error: (error) => {
          expect(error.status).toBe(400);
          done();
        },
      });
      httpMock.expectOne((r) => r.url === API_PATHS.orchestratorPause).flush({ error: 'Cannot pause' }, { status: 400, statusText: 'Bad Request' });
      expect(service.pauseResumeLoading()).toBe(false);
    });
  });

  describe('startOrchestrator / stopOrchestrator', () => {
    it('startOrchestrator() updates orchestratorStatus on success and clears startStopLoading', (done) => {
      service.startOrchestrator().subscribe((status) => {
        expect(status.state).toBe('RUNNING');
        expect(service.orchestratorStatus()?.state).toBe('RUNNING');
        done();
      });
      httpMock.expectOne((r) => r.url === API_PATHS.orchestratorStart).flush({ state: 'RUNNING', session_state: null, trading_enabled: true });
      expect(service.startStopLoading()).toBe(false);
    });

    it('stopOrchestrator() updates orchestratorStatus on success and clears startStopLoading', (done) => {
      service.stopOrchestrator().subscribe((status) => {
        expect(status.state).toBe('STOPPED');
        done();
      });
      httpMock.expectOne((r) => r.url === API_PATHS.orchestratorStop).flush({ state: 'STOPPED', session_state: null, trading_enabled: false });
      expect(service.startStopLoading()).toBe(false);
    });

    it('startOrchestrator() propagates a failure and still clears startStopLoading', (done) => {
      service.startOrchestrator().subscribe({
        error: (error) => {
          expect(error.status).toBe(500);
          done();
        },
      });
      httpMock.expectOne((r) => r.url === API_PATHS.orchestratorStart).flush({ error: 'Broker unreachable' }, { status: 500, statusText: 'Server Error' });
      expect(service.startStopLoading()).toBe(false);
    });

    it('uses its own loading signal, independent of pauseResumeLoading', (done) => {
      service.startOrchestrator().subscribe(() => {
        expect(service.pauseResumeLoading()).toBe(false);
        done();
      });
      expect(service.startStopLoading()).toBe(true);
      expect(service.pauseResumeLoading()).toBe(false);
      httpMock.expectOne((r) => r.url === API_PATHS.orchestratorStart).flush({ state: 'RUNNING', session_state: null, trading_enabled: true });
    });
  });

  describe('connectMarketData / disconnectMarketData / refreshContext', () => {
    it('connectMarketData() completes on success and clears marketActionLoading, without touching any stored signal', (done) => {
      const beforeMarketStatus = service.marketStatus();
      service.connectMarketData().subscribe(() => {
        expect(service.marketStatus()).toBe(beforeMarketStatus); // response shape differs from MarketStatus — not parsed into it
        done();
      });
      expect(service.marketActionLoading()).toBe(true);
      httpMock.expectOne((r) => r.url === API_PATHS.marketConnect).flush({ status: 'connecting', state: 'CONNECTING' });
      expect(service.marketActionLoading()).toBe(false);
    });

    it('disconnectMarketData() completes on success and clears marketActionLoading', (done) => {
      service.disconnectMarketData().subscribe(() => done());
      httpMock.expectOne((r) => r.url === API_PATHS.marketDisconnect).flush({ status: 'disconnected', state: 'DISCONNECTED' });
      expect(service.marketActionLoading()).toBe(false);
    });

    it('connectMarketData() propagates a failure and still clears marketActionLoading', (done) => {
      service.connectMarketData().subscribe({
        error: (error) => {
          expect(error.status).toBe(502);
          done();
        },
      });
      httpMock.expectOne((r) => r.url === API_PATHS.marketConnect).flush({ error: 'Dhan unreachable' }, { status: 502, statusText: 'Bad Gateway' });
      expect(service.marketActionLoading()).toBe(false);
    });

    it('refreshContext() completes on success and clears contextRefreshLoading', (done) => {
      service.refreshContext().subscribe(() => done());
      expect(service.contextRefreshLoading()).toBe(true);
      httpMock.expectOne((r) => r.url === API_PATHS.contextRefresh).flush({ reason: 'manual', status: 'ok', score: 0, timestamp: '' });
      expect(service.contextRefreshLoading()).toBe(false);
    });

    it('refreshContext() propagates a failure and still clears contextRefreshLoading', (done) => {
      service.refreshContext().subscribe({
        error: (error) => {
          expect(error.status).toBe(500);
          done();
        },
      });
      httpMock.expectOne((r) => r.url === API_PATHS.contextRefresh).flush({ error: 'boom' }, { status: 500, statusText: 'Server Error' });
      expect(service.contextRefreshLoading()).toBe(false);
    });
  });

  describe('changeTradingMode', () => {
    it('updates brokerMode on success and clears tradingModeLoading', (done) => {
      service.changeTradingMode('LIVE').subscribe((status) => {
        expect(status.mode).toBe('LIVE');
        expect(service.brokerMode()?.mode).toBe('LIVE');
        done();
      });
      expect(service.tradingModeLoading()).toBe(true);
      httpMock.expectOne((r) => r.url === API_PATHS.brokerChangeMode).flush({ status: 'mode changed', is_active: true, mode: 'LIVE' });
      expect(service.tradingModeLoading()).toBe(false);
    });

    it('propagates a failure and still clears tradingModeLoading', (done) => {
      service.changeTradingMode('LIVE').subscribe({
        error: (error) => {
          expect(error.status).toBe(409);
          done();
        },
      });
      httpMock
        .expectOne((r) => r.url === API_PATHS.brokerChangeMode)
        .flush({ error: 'Cannot switch trading mode while orchestrator is RUNNING' }, { status: 409, statusText: 'Conflict' });
      expect(service.tradingModeLoading()).toBe(false);
    });
  });

  describe('auto-refresh timer', () => {
    it('refreshes automatically on the configured interval while enabled', fakeAsync(() => {
      // discard the immediate first-tick-free window; effect() runs once synchronously on construction via flushEffects-equivalent (TestBed auto-flush not guaranteed here) — trigger explicitly.
      TestBed.flushEffects();
      service.refreshIntervalMs.set(10_000);
      TestBed.flushEffects();

      tick(10_000);
      flushAllWithDefaults();
      expect(service.lastRefreshedAt()).not.toBeNull();

      service.ngOnDestroy();
      tick(20_000); // no further requests once torn down
    }));

    it('does not auto-refresh once disabled', fakeAsync(() => {
      service.autoRefreshEnabled.set(false);
      TestBed.flushEffects();
      tick(60_000);
      httpMock.expectNone((r) => ALL_PATHS.includes(r.url));
      expect(service.lastRefreshedAt()).toBeNull();
      service.ngOnDestroy();
    }));
  });
});
