import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { signal } from '@angular/core';
import { of, throwError } from 'rxjs';

import { DashboardComponent } from '@features/dashboard/dashboard.component';
import { DashboardService } from '@features/dashboard/services/dashboard.service';
import { NotificationService } from '@core/services/notification.service';
import { provideTestAppEnvironment } from '@core/testing/app-environment.testing';
import type { OrchestratorHealth, OrchestratorStatus } from '@features/dashboard/models/orchestrator.model';
import type { MarketStatus, TradingSessionInfo } from '@features/dashboard/models/market-status.model';
import type { BrokerModeStatus, PnLSummary, Wallet } from '@features/dashboard/models/broker.model';
import type { ApiError } from '@core/models/api-error.model';

class FakeDashboardService {
  orchestratorStatus = signal<OrchestratorStatus | null>(null);
  orchestratorHealth = signal<OrchestratorHealth | null>(null);
  marketStatus = signal<MarketStatus | null>(null);
  tradingSession = signal<TradingSessionInfo | null>(null);
  wallet = signal<Wallet | null>(null);
  pnl = signal<PnLSummary | null>(null);
  brokerMode = signal<BrokerModeStatus | null>(null);
  openPositions = signal<unknown[]>([]);
  openTrades = signal<unknown[]>([]);
  orders = signal<unknown[]>([]);
  recentTrades = signal<unknown[]>([]);
  recentOrders = signal<unknown[]>([]);
  recentEvents = signal<unknown[]>([]);
  failedSections = signal<ReadonlySet<string>>(new Set());
  loading = signal(false);
  lastRefreshedAt = signal<Date | null>(null);
  autoRefreshEnabled = signal(true);
  refreshIntervalMs = signal(30_000);
  pauseResumeLoading = signal(false);
  startStopLoading = signal(false);
  marketActionLoading = signal(false);
  contextRefreshLoading = signal(false);
  tradingModeLoading = signal(false);

  pendingOrdersCount = signal(0);
  rejectedOrdersCount = signal(0);
  completedOrdersCount = signal(0);

  refreshSpy = jasmine.createSpy('refresh');
  pauseTradingSpy = jasmine.createSpy('pauseTrading').and.returnValue(of({ state: 'PAUSED', session_state: null, trading_enabled: false }));
  resumeTradingSpy = jasmine.createSpy('resumeTrading').and.returnValue(of({ state: 'RUNNING', session_state: null, trading_enabled: true }));
  startOrchestratorSpy = jasmine.createSpy('startOrchestrator').and.returnValue(of({ state: 'RUNNING', session_state: null, trading_enabled: true }));
  stopOrchestratorSpy = jasmine.createSpy('stopOrchestrator').and.returnValue(of({ state: 'STOPPED', session_state: null, trading_enabled: false }));
  connectMarketDataSpy = jasmine.createSpy('connectMarketData').and.returnValue(of(undefined));
  disconnectMarketDataSpy = jasmine.createSpy('disconnectMarketData').and.returnValue(of(undefined));
  refreshContextSpy = jasmine.createSpy('refreshContext').and.returnValue(of(undefined));
  changeTradingModeSpy = jasmine.createSpy('changeTradingMode').and.returnValue(of({ status: 'mode changed', is_active: true, mode: 'LIVE' }));

  refresh(): void {
    this.refreshSpy();
  }

  pauseTrading() {
    return this.pauseTradingSpy();
  }

  resumeTrading() {
    return this.resumeTradingSpy();
  }

  startOrchestrator() {
    return this.startOrchestratorSpy();
  }

  stopOrchestrator() {
    return this.stopOrchestratorSpy();
  }

  connectMarketData() {
    return this.connectMarketDataSpy();
  }

  disconnectMarketData() {
    return this.disconnectMarketDataSpy();
  }

  refreshContext() {
    return this.refreshContextSpy();
  }

  changeTradingMode(mode: 'PAPER' | 'LIVE') {
    return this.changeTradingModeSpy(mode);
  }
}

/**
 * `DashboardComponent` deliberately keeps every derived signal/handler
 * `protected` (template-only API, not a public component contract) —
 * this test file reaches past that via a single typed cast (declaring
 * only the members these tests touch) rather than making them public
 * just for testability.
 */
interface TestableDashboard {
  appStatusLabel(): string;
  appStatusTone(): string;
  appStatusDetail(): string;
  netPnl(): number;
  netPnlTone(): string;
  realisedPnlTone(): string;
  unrealisedPnlTone(): string;
  engineSummary(): { label: string; detail: string };
  canSwitchTradingMode(): boolean;
  onRefresh(): void;
  onAutoRefreshToggled(enabled: boolean): void;
  onIntervalChanged(intervalMs: number): void;
  onPause(): void;
  onResume(): void;
  onStart(): void;
  onStop(): void;
  onConnectMarket(): void;
  onDisconnectMarket(): void;
  onRefreshContext(): void;
  onTradingModeChangeConfirmed(mode: 'PAPER' | 'LIVE'): void;
}

function setup() {
  TestBed.configureTestingModule({
    imports: [DashboardComponent],
    providers: [provideTestAppEnvironment(), provideRouter([]), { provide: DashboardService, useClass: FakeDashboardService }],
  }).overrideComponent(DashboardComponent, { set: { providers: [] } }); // don't let the component's own route-level DashboardService provider shadow the fake

  const fixture = TestBed.createComponent(DashboardComponent);
  const service = TestBed.inject(DashboardService) as unknown as FakeDashboardService;
  const component = fixture.componentInstance as unknown as TestableDashboard;
  fixture.detectChanges();
  return { fixture, service, component };
}

describe('DashboardComponent', () => {
  it('calls refresh() on init', () => {
    const { service } = setup();
    expect(service.refreshSpy).toHaveBeenCalledTimes(1);
  });

  describe('appStatusLabel/tone', () => {
    it('is Unknown/neutral before any data has loaded', () => {
      const { component } = setup();
      expect(component.appStatusLabel()).toBe('Unknown');
      expect(component.appStatusTone()).toBe('neutral');
    });

    it('reflects the orchestrator state once loaded', () => {
      const { fixture, service, component } = setup();
      service.orchestratorStatus.set({ state: 'RUNNING', session_state: 'TRADING_ACTIVE', trading_enabled: true });
      fixture.detectChanges();
      expect(component.appStatusLabel()).toBe('Running');
      expect(component.appStatusTone()).toBe('success');
      expect(component.appStatusDetail()).toBe('Trading enabled');
    });
  });

  describe('P&L tones', () => {
    it('is success for positive, danger for negative, neutral for zero', () => {
      const { fixture, service, component } = setup();
      service.pnl.set({ realised_pnl: 100, unrealised_pnl: -50, total_charges: 0, net_pnl: 50, trade_count: 1, winning_trades: 1, losing_trades: 0, win_rate_percent: 100 });
      fixture.detectChanges();
      expect(component.netPnlTone()).toBe('success');
      expect(component.realisedPnlTone()).toBe('success');
      expect(component.unrealisedPnlTone()).toBe('danger');
    });

    it('defaults net P&L to 0 when no data has loaded', () => {
      const { component } = setup();
      expect(component.netPnl()).toBe(0);
      expect(component.netPnlTone()).toBe('neutral');
    });
  });

  describe('engineSummary', () => {
    it('is Healthy when every monitor is running', () => {
      const { fixture, service, component } = setup();
      service.orchestratorHealth.set({
        healthy: true,
        broker_connected: true,
        market_data_connected: true,
        database_healthy: true,
        monitors: { instrument: true, scanner: true, context: true, order: true, trade: true, decision: true },
        checked_at: '',
      });
      fixture.detectChanges();
      expect(component.engineSummary().label).toBe('Healthy');
      expect(component.engineSummary().detail).toBe('6/6 monitors running');
    });

    it('is Warning when some but not all monitors are running', () => {
      const { fixture, service, component } = setup();
      service.orchestratorHealth.set({
        healthy: true,
        broker_connected: true,
        market_data_connected: true,
        database_healthy: true,
        monitors: { instrument: true, scanner: false, context: true, order: false, trade: true, decision: true },
        checked_at: '',
      });
      fixture.detectChanges();
      expect(component.engineSummary().label).toBe('Warning');
    });

    it('is Critical when no monitors are running', () => {
      const { fixture, service, component } = setup();
      service.orchestratorHealth.set({
        healthy: false,
        broker_connected: false,
        market_data_connected: false,
        database_healthy: false,
        monitors: { instrument: false, scanner: false, context: false, order: false, trade: false, decision: false },
        checked_at: '',
      });
      fixture.detectChanges();
      expect(component.engineSummary().label).toBe('Critical');
    });
  });

  describe('toolbar interactions', () => {
    it('onRefresh() calls the service', () => {
      const { service, component } = setup();
      service.refreshSpy.calls.reset();
      component.onRefresh();
      expect(service.refreshSpy).toHaveBeenCalledTimes(1);
    });

    it('onAutoRefreshToggled() writes to the service signal', () => {
      const { service, component } = setup();
      component.onAutoRefreshToggled(false);
      expect(service.autoRefreshEnabled()).toBe(false);
    });

    it('onIntervalChanged() writes to the service signal', () => {
      const { service, component } = setup();
      component.onIntervalChanged(60_000);
      expect(service.refreshIntervalMs()).toBe(60_000);
    });
  });

  describe('pause/resume', () => {
    it('onPause() calls pauseTrading() on the service', () => {
      const { service, component } = setup();
      component.onPause();
      expect(service.pauseTradingSpy).toHaveBeenCalledTimes(1);
    });

    it('onResume() calls resumeTrading() on the service', () => {
      const { service, component } = setup();
      component.onResume();
      expect(service.resumeTradingSpy).toHaveBeenCalledTimes(1);
    });

    it('shows a notification when pause fails', () => {
      const { service, component } = setup();
      const apiError: ApiError = { status: 400, message: 'Cannot pause right now.', timestamp: new Date().toISOString() };
      service.pauseTradingSpy.and.returnValue(throwError(() => apiError));
      const notifications = TestBed.inject(NotificationService);

      component.onPause();

      expect(notifications.all().length).toBe(1);
      expect(notifications.all()[0].message).toBe('Cannot pause right now.');
    });
  });

  describe('start/stop/market-connect/context-refresh', () => {
    it('onStart() calls startOrchestrator() and then refreshes the whole dashboard on success', () => {
      const { service, component } = setup();
      service.refreshSpy.calls.reset(); // setup()'s own fixture.detectChanges() already triggered one refresh() via ngOnInit
      component.onStart();
      expect(service.startOrchestratorSpy).toHaveBeenCalledTimes(1);
      expect(service.refreshSpy).toHaveBeenCalledTimes(1);
    });

    it('onStop() calls stopOrchestrator() and then refreshes', () => {
      const { service, component } = setup();
      service.refreshSpy.calls.reset();
      component.onStop();
      expect(service.stopOrchestratorSpy).toHaveBeenCalledTimes(1);
      expect(service.refreshSpy).toHaveBeenCalledTimes(1);
    });

    it('onConnectMarket() calls connectMarketData() and then refreshes', () => {
      const { service, component } = setup();
      service.refreshSpy.calls.reset();
      component.onConnectMarket();
      expect(service.connectMarketDataSpy).toHaveBeenCalledTimes(1);
      expect(service.refreshSpy).toHaveBeenCalledTimes(1);
    });

    it('onDisconnectMarket() calls disconnectMarketData() and then refreshes', () => {
      const { service, component } = setup();
      service.refreshSpy.calls.reset();
      component.onDisconnectMarket();
      expect(service.disconnectMarketDataSpy).toHaveBeenCalledTimes(1);
      expect(service.refreshSpy).toHaveBeenCalledTimes(1);
    });

    it('onRefreshContext() calls refreshContext() and then refreshes', () => {
      const { service, component } = setup();
      service.refreshSpy.calls.reset();
      component.onRefreshContext();
      expect(service.refreshContextSpy).toHaveBeenCalledTimes(1);
      expect(service.refreshSpy).toHaveBeenCalledTimes(1);
    });

    it('shows a notification when start fails, without refreshing', () => {
      const { service, component } = setup();
      service.refreshSpy.calls.reset();
      const apiError: ApiError = { status: 500, message: 'Broker start failed.', timestamp: new Date().toISOString() };
      service.startOrchestratorSpy.and.returnValue(throwError(() => apiError));
      const notifications = TestBed.inject(NotificationService);

      component.onStart();

      expect(notifications.all().length).toBe(1);
      expect(notifications.all()[0].message).toBe('Broker start failed.');
      expect(service.refreshSpy).not.toHaveBeenCalled();
    });

    it('falls back to a generic message when the API error has none', () => {
      const { service, component } = setup();
      const apiError: ApiError = { status: 500, message: '', timestamp: new Date().toISOString() };
      service.connectMarketDataSpy.and.returnValue(throwError(() => apiError));
      const notifications = TestBed.inject(NotificationService);

      component.onConnectMarket();

      expect(notifications.all()[0].message).toBe('Failed to connect the market feed.');
    });
  });

  describe('canSwitchTradingMode', () => {
    it('is true before orchestratorStatus has loaded (null state)', () => {
      const { component } = setup();
      expect(component.canSwitchTradingMode()).toBe(true);
    });

    it('is true while READY/STOPPED/FAILED', () => {
      const { fixture, service, component } = setup();
      for (const state of ['READY', 'STOPPED', 'FAILED'] as const) {
        service.orchestratorStatus.set({ state, session_state: null, trading_enabled: false });
        fixture.detectChanges();
        expect(component.canSwitchTradingMode()).toBe(true);
      }
    });

    it('is false while STARTING/RUNNING/PAUSED/RECOVERING/STOPPING', () => {
      const { fixture, service, component } = setup();
      for (const state of ['STARTING', 'RUNNING', 'PAUSED', 'RECOVERING', 'STOPPING'] as const) {
        service.orchestratorStatus.set({ state, session_state: null, trading_enabled: true });
        fixture.detectChanges();
        expect(component.canSwitchTradingMode()).toBe(false);
      }
    });
  });

  describe('onTradingModeChangeConfirmed', () => {
    it('calls changeTradingMode() and then refreshes the whole dashboard on success', () => {
      const { service, component } = setup();
      service.refreshSpy.calls.reset();
      component.onTradingModeChangeConfirmed('LIVE');
      expect(service.changeTradingModeSpy).toHaveBeenCalledWith('LIVE');
      expect(service.refreshSpy).toHaveBeenCalledTimes(1);
    });

    it('shows a notification when the switch fails, without refreshing', () => {
      const { service, component } = setup();
      service.refreshSpy.calls.reset();
      const apiError: ApiError = { status: 409, message: 'Cannot switch trading mode while orchestrator is RUNNING.', timestamp: new Date().toISOString() };
      service.changeTradingModeSpy.and.returnValue(throwError(() => apiError));
      const notifications = TestBed.inject(NotificationService);

      component.onTradingModeChangeConfirmed('LIVE');

      expect(notifications.all().length).toBe(1);
      expect(notifications.all()[0].message).toBe('Cannot switch trading mode while orchestrator is RUNNING.');
      expect(service.refreshSpy).not.toHaveBeenCalled();
    });
  });
});
