import type { OnDestroy, WritableSignal } from '@angular/core';
import { Injectable, computed, effect, inject, signal } from '@angular/core';
import type { Observable } from 'rxjs';
import { catchError, finalize, forkJoin, map, of, tap } from 'rxjs';

import { ApiService } from '@core/api/api.service';
import { LoggerService } from '@core/services/logger.service';
import { API_PATHS } from '@core/constants/api-paths.constants';
import type { ApiError } from '@core/models/api-error.model';

import type { OrchestratorHealth, OrchestratorStatus } from '@features/dashboard/models/orchestrator.model';
import type { MarketStatus, TradingSessionInfo } from '@features/dashboard/models/market-status.model';
import type { BrokerModeStatus, BrokerOrder, BrokerPosition, OrderStatus, PnLSummary, TradingMode, Wallet } from '@features/dashboard/models/broker.model';
import type { ManagedTrade } from '@features/dashboard/models/managed-trade.model';
import type { OrderHistoryEntry, TradeHistoryEntry } from '@features/dashboard/models/history.model';
import type { AuditLogEntry } from '@features/dashboard/models/audit-log.model';

const PENDING_ORDER_STATUSES = new Set<OrderStatus>(['PENDING', 'SUBMITTED', 'OPEN', 'ACCEPTED', 'PARTIALLY_FILLED']);
// FAILED/TIMEOUT are bucketed with REJECTED — all three mean "did not
// reach the exchange as a live order," which is what an operator means
// by "Rejected Orders" here, even though the backend's OrderStatus enum
// tracks the failure reason more precisely for the raw table below.
const REJECTED_ORDER_STATUSES = new Set<OrderStatus>(['REJECTED', 'FAILED', 'TIMEOUT']);
const COMPLETED_ORDER_STATUSES = new Set<OrderStatus>(['FILLED']);

const DEFAULT_REFRESH_INTERVAL_MS = 30_000;
const MIN_REFRESH_INTERVAL_MS = 5_000;

export type DashboardSection =
  | 'orchestratorStatus'
  | 'orchestratorHealth'
  | 'marketStatus'
  | 'tradingSession'
  | 'wallet'
  | 'pnl'
  | 'brokerMode'
  | 'openPositions'
  | 'openTrades'
  | 'orders'
  | 'recentTrades'
  | 'recentOrders'
  | 'recentEvents';

/**
 * Route-scoped (see app.routes.ts's `providers: [DashboardService]` on
 * the dashboard route — deliberately NOT `providedIn: 'root'`) so its
 * auto-refresh timer starts when the dashboard route activates and is
 * torn down via ngOnDestroy when the user navigates away, instead of
 * quietly polling the backend forever in the background.
 *
 * Owns exactly two things: the raw per-section data signals (one GET
 * each, fetched in parallel by refresh()) and the small set of computed
 * signals derived from them (order-status buckets, P&L tone). No
 * business logic beyond that — order bucketing is presentation
 * grouping, not a trading decision.
 */
@Injectable()
export class DashboardService implements OnDestroy {
  private readonly api = inject(ApiService);
  private readonly logger = inject(LoggerService);

  readonly orchestratorStatus = signal<OrchestratorStatus | null>(null);
  readonly orchestratorHealth = signal<OrchestratorHealth | null>(null);
  readonly marketStatus = signal<MarketStatus | null>(null);
  readonly tradingSession = signal<TradingSessionInfo | null>(null);
  readonly wallet = signal<Wallet | null>(null);
  readonly pnl = signal<PnLSummary | null>(null);
  readonly brokerMode = signal<BrokerModeStatus | null>(null);
  readonly openPositions = signal<BrokerPosition[]>([]);
  readonly openTrades = signal<ManagedTrade[]>([]);
  readonly orders = signal<BrokerOrder[]>([]);
  readonly recentTrades = signal<TradeHistoryEntry[]>([]);
  readonly recentOrders = signal<OrderHistoryEntry[]>([]);
  readonly recentEvents = signal<AuditLogEntry[]>([]);

  /** Sections whose most recent fetch failed — the dashboard degrades that one card/table to an error state instead of blanking the whole page. */
  readonly failedSections = signal<ReadonlySet<DashboardSection>>(new Set());

  readonly loading = signal(false);
  readonly lastRefreshedAt = signal<Date | null>(null);

  readonly autoRefreshEnabled = signal(true);
  readonly refreshIntervalMs = signal(DEFAULT_REFRESH_INTERVAL_MS);

  readonly pendingOrdersCount = computed(() => this.orders().filter((o) => PENDING_ORDER_STATUSES.has(o.status)).length);
  readonly rejectedOrdersCount = computed(() => this.orders().filter((o) => REJECTED_ORDER_STATUSES.has(o.status)).length);
  readonly completedOrdersCount = computed(() => this.orders().filter((o) => COMPLETED_ORDER_STATUSES.has(o.status)).length);

  readonly pauseResumeLoading = signal(false);
  readonly startStopLoading = signal(false);
  readonly marketActionLoading = signal(false);
  readonly contextRefreshLoading = signal(false);
  readonly tradingModeLoading = signal(false);

  private timerId: ReturnType<typeof setInterval> | null = null;

  constructor() {
    effect(() => {
      const enabled = this.autoRefreshEnabled();
      const intervalMs = Math.max(MIN_REFRESH_INTERVAL_MS, this.refreshIntervalMs());
      this.stopTimer();
      if (enabled) {
        this.timerId = setInterval(() => this.refresh(), intervalMs);
      }
    });
  }

  ngOnDestroy(): void {
    this.stopTimer();
  }

  refresh(): void {
    this.loading.set(true);
    const failed = new Set<DashboardSection>();

    forkJoin({
      orchestratorStatus: this.fetchSection('orchestratorStatus', API_PATHS.orchestratorStatus, this.orchestratorStatus, failed),
      orchestratorHealth: this.fetchSection('orchestratorHealth', API_PATHS.orchestratorHealth, this.orchestratorHealth, failed),
      marketStatus: this.fetchSection('marketStatus', API_PATHS.marketStatus, this.marketStatus, failed),
      tradingSession: this.fetchSection('tradingSession', API_PATHS.contextSession, this.tradingSession, failed),
      wallet: this.fetchSection('wallet', API_PATHS.brokerWallet, this.wallet, failed),
      pnl: this.fetchSection('pnl', API_PATHS.brokerPnl, this.pnl, failed),
      brokerMode: this.fetchSection('brokerMode', API_PATHS.brokerMode, this.brokerMode, failed),
      openPositions: this.fetchSection('openPositions', API_PATHS.brokerOpenPositions, this.openPositions, failed),
      openTrades: this.fetchSection('openTrades', API_PATHS.tradeOpen, this.openTrades, failed),
      orders: this.fetchSection('orders', API_PATHS.brokerOrders, this.orders, failed),
      recentTrades: this.fetchSection('recentTrades', API_PATHS.tradesHistory, this.recentTrades, failed, { limit: 10 }),
      recentOrders: this.fetchSection('recentOrders', API_PATHS.ordersHistory, this.recentOrders, failed, { limit: 10 }),
      recentEvents: this.fetchSection('recentEvents', API_PATHS.auditLogs, this.recentEvents, failed, { limit: 20 }),
    })
      .pipe(finalize(() => this.loading.set(false)))
      .subscribe(() => {
        this.failedSections.set(failed);
        this.lastRefreshedAt.set(new Date());
        if (failed.size > 0) {
          this.logger.warn(`DashboardService: refresh completed with ${failed.size} section(s) failing`, [...failed]);
        }
      });
  }

  pauseTrading(): Observable<OrchestratorStatus> {
    return this.postOrchestratorAction(API_PATHS.orchestratorPause, 'pause', 'paused', this.pauseResumeLoading);
  }

  resumeTrading(): Observable<OrchestratorStatus> {
    return this.postOrchestratorAction(API_PATHS.orchestratorResume, 'resume', 'resumed', this.pauseResumeLoading);
  }

  startOrchestrator(): Observable<OrchestratorStatus> {
    return this.postOrchestratorAction(API_PATHS.orchestratorStart, 'start', 'started', this.startStopLoading);
  }

  stopOrchestrator(): Observable<OrchestratorStatus> {
    return this.postOrchestratorAction(API_PATHS.orchestratorStop, 'stop', 'stopped', this.startStopLoading);
  }

  changeTradingMode(mode: TradingMode): Observable<BrokerModeStatus> {
    this.tradingModeLoading.set(true);
    return this.api.post<BrokerModeStatus>(API_PATHS.brokerChangeMode, { mode }).pipe(
      tap((status) => {
        this.brokerMode.set(status);
        this.logger.info(`DashboardService: trading mode switched to ${status.mode}`);
      }),
      catchError((error: ApiError) => {
        this.logger.warn(`DashboardService: failed to switch trading mode to ${mode}`, { status: error.status });
        throw error;
      }),
      finalize(() => this.tradingModeLoading.set(false)),
    );
  }

  /**
   * Neither `market/connect`/`disconnect` nor `context/refresh` return a
   * body shaped like anything this service stores as a signal (see
   * their route docstrings — different field names than `MarketStatus`/
   * `TradingSessionInfo`), so unlike the orchestrator actions above,
   * these don't try to update a signal directly from the response.
   * `DashboardComponent` calls `refresh()` itself once the action
   * succeeds to pick up the change via the normal `GET` endpoints.
   */
  connectMarketData(): Observable<void> {
    return this.postMarketAction(API_PATHS.marketConnect, 'connect', 'connect');
  }

  disconnectMarketData(): Observable<void> {
    return this.postMarketAction(API_PATHS.marketDisconnect, 'disconnect', 'disconnect');
  }

  refreshContext(): Observable<void> {
    this.contextRefreshLoading.set(true);
    return this.api.post<unknown>(API_PATHS.contextRefresh, {}).pipe(
      tap(() => this.logger.info('DashboardService: context refresh requested')),
      map(() => void 0),
      catchError((error: ApiError) => {
        this.logger.warn('DashboardService: failed to refresh context', { status: error.status });
        throw error;
      }),
      finalize(() => this.contextRefreshLoading.set(false)),
    );
  }

  /**
   * Sets state on success and rethrows on failure — deliberately does
   * NOT push a notification itself (matching AuthService.login()'s
   * established pattern: services orchestrate state/API calls, the
   * calling component decides how to surface success/failure to the
   * operator, since only it knows the right UI context for that).
   */
  private postOrchestratorAction(
    path: string,
    verb: string,
    pastTenseVerb: string,
    loading: WritableSignal<boolean>,
  ): Observable<OrchestratorStatus> {
    loading.set(true);
    return this.api.post<OrchestratorStatus>(path, {}).pipe(
      tap((status) => {
        this.orchestratorStatus.set(status);
        this.logger.info(`DashboardService: trading ${pastTenseVerb}`);
      }),
      catchError((error: ApiError) => {
        this.logger.warn(`DashboardService: failed to ${verb} trading`, { status: error.status });
        throw error;
      }),
      finalize(() => loading.set(false)),
    );
  }

  private postMarketAction(path: string, verb: string, pastTenseVerb: string): Observable<void> {
    this.marketActionLoading.set(true);
    return this.api.post<unknown>(path, {}).pipe(
      tap(() => this.logger.info(`DashboardService: market data ${pastTenseVerb} requested`)),
      map(() => void 0),
      catchError((error: ApiError) => {
        this.logger.warn(`DashboardService: failed to ${verb} market data`, { status: error.status });
        throw error;
      }),
      finalize(() => this.marketActionLoading.set(false)),
    );
  }

  /**
   * One GET, normalized so it never errors into the outer forkJoin (a
   * failing "recent events" call must not blank out P&L too) — on
   * failure it logs, records the section as failed, and simply doesn't
   * call `.set()`, leaving the target signal at whatever it already
   * held (its initial `null`/`[]` default on first load, or the last
   * known-good value on a later failed refresh) rather than clearing
   * already-good data off the screen.
   */
  private fetchSection<T>(
    section: DashboardSection,
    path: string,
    target: WritableSignal<T>,
    failed: Set<DashboardSection>,
    query?: Record<string, string | number>,
  ): Observable<T | undefined> {
    return this.api.get<T>(path, query).pipe(
      tap((value) => target.set(value)),
      catchError((error: ApiError) => {
        this.logger.warn(`DashboardService: failed to load '${section}'`, { status: error.status, path });
        failed.add(section);
        return of(undefined);
      }),
    );
  }

  private stopTimer(): void {
    if (this.timerId !== null) {
      clearInterval(this.timerId);
      this.timerId = null;
    }
  }
}
