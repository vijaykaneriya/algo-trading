import type { OnDestroy } from '@angular/core';
import { Injectable, computed, effect, inject, signal } from '@angular/core';
import { catchError, finalize, forkJoin, map, of, tap } from 'rxjs';
import type { Observable } from 'rxjs';

import { ApiService } from '@core/api/api.service';
import { LoggerService } from '@core/services/logger.service';
import { NotificationService } from '@core/services/notification.service';
import { API_PATHS } from '@core/constants/api-paths.constants';
import type { ApiError } from '@core/models/api-error.model';
import type { AuditLogEntry } from '@features/dashboard/models/audit-log.model';
import type { BrokerModeStatus } from '@features/dashboard/models/broker.model';

import {
  AUDIT_LOGS_FETCH_LIMIT,
  DEFAULT_POLL_INTERVAL_MS,
  EXECUTION_SAMPLE_LIMIT,
  MIN_POLL_INTERVAL_MS,
  ORDERS_FETCH_LIMIT,
} from '@features/order-center/order-center.constants';
import type { Order, RawOrder } from '@features/order-center/models/order.model';
import { toOrder } from '@features/order-center/models/order.model';
import type { ExecutionDetail, RawExecutionDetail, RawExecutionHistoryResponse } from '@features/order-center/models/execution-detail.model';
import { toExecutionDetail } from '@features/order-center/models/execution-detail.model';
import type { OrderEnrichment } from '@features/order-center/models/order-enrichment.model';
import { notAttemptedEnrichment } from '@features/order-center/models/order-enrichment.model';
import type { OrderFilters } from '@features/order-center/models/order-filters.model';
import { emptyOrderFilters } from '@features/order-center/models/order-filters.model';
import { findByBrokerOrderId } from '@features/order-center/utils/order-execution-correlation.util';
import { averageExecutionTimeSeconds, averageFillTimeSeconds } from '@features/order-center/utils/order-summary.util';

/**
 * Route-scoped (provided in `OrderCenterComponent`'s own `providers:
 * [...]`, same reasoning as `DecisionService`/`RiskCenterService`).
 *
 * **No `RealtimeService` injected.** `'order'`/`'broker'` are valid
 * strings in `RealtimeEventCategory`'s type union, but grepping every
 * `.broadcast(` call site in the backend confirms nothing ever sends to
 * them — only `'strategy'`/`'market'` are ever broadcast. Polling is the
 * only "live-ish" mechanism here.
 *
 * **Primary order data comes from `GET /orders/history`** (DB-persisted,
 * stable row IDs, survives a backend restart) — NOT `GET /broker/orders`
 * or the in-memory `/execution/*` routes, which are richer per-row but
 * unbounded/volatile/keyless. `OrderModel` (the DB table backing
 * `/orders/history`) has no `trade_id` column, only `broker_order_id` —
 * so best-effort enrichment (`loadEnrichmentFor`) matches on
 * `broker_order_id` against the full `/execution/orders` set, not a
 * direct `/execution/{trade_id}` call (there is no `trade_id` on a
 * freshly-selected row to call it with).
 *
 * **`cancelOrder()` must never be wired to a bare click** — the caller
 * (the order detail dialog) is responsible for confirm-gating via
 * `ConfirmDialogComponent`, same discipline as
 * `RiskCenterService.submitConfigUpdate()`. No modify method exists on
 * this service at all — there is no backend capability to call.
 */
@Injectable()
export class OrderCenterService implements OnDestroy {
  private readonly api = inject(ApiService);
  private readonly logger = inject(LoggerService);
  private readonly notifications = inject(NotificationService);

  private readonly _orders = signal<Order[]>([]);
  readonly orders = this._orders.asReadonly();

  private readonly _executionSample = signal<ExecutionDetail[]>([]);
  readonly executionSample = this._executionSample.asReadonly();

  private readonly _brokerMode = signal<BrokerModeStatus | null>(null);
  readonly brokerMode = this._brokerMode.asReadonly();

  readonly loading = signal(false);
  readonly error = signal<string | null>(null);
  readonly lastRefreshedAt = signal<Date | null>(null);

  private readonly _filters = signal<OrderFilters>(emptyOrderFilters());
  readonly filters = this._filters.asReadonly();

  private readonly _selectedOrderId = signal<string | null>(null);
  readonly selectedOrderId = this._selectedOrderId.asReadonly();

  private readonly _auditEntries = signal<AuditLogEntry[]>([]);
  readonly auditEntries = this._auditEntries.asReadonly();
  readonly auditLoading = signal(false);
  private auditLoaded = false;

  private readonly _enrichment = signal<OrderEnrichment>(notAttemptedEnrichment());
  readonly enrichment = this._enrichment.asReadonly();
  readonly enrichmentLoading = signal(false);

  readonly autoPollEnabled = signal(true);
  readonly pollIntervalMs = signal(DEFAULT_POLL_INTERVAL_MS);

  private timerId: ReturnType<typeof setInterval> | null = null;

  readonly filteredOrders = computed(() => {
    const filters = this._filters();
    const search = filters.search.trim().toLowerCase();
    return this._orders().filter((o) => {
      if (filters.status && o.status !== filters.status) return false;
      if (search) {
        const haystack = `${o.id} ${o.brokerOrderId} ${o.symbol}`.toLowerCase();
        if (!haystack.includes(search)) return false;
      }
      return true;
    });
  });

  readonly selectedOrder = computed(() => {
    const id = this._selectedOrderId();
    return id ? (this._orders().find((o) => o.id === id) ?? null) : null;
  });

  readonly avgExecutionTimeSeconds = computed(() => averageExecutionTimeSeconds(this._executionSample()));
  readonly avgFillTimeSeconds = computed(() => averageFillTimeSeconds(this._executionSample()));

  constructor() {
    effect(() => {
      const enabled = this.autoPollEnabled();
      const intervalMs = Math.max(MIN_POLL_INTERVAL_MS, this.pollIntervalMs());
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
    this.error.set(null);
    const symbol = this._filters().symbol.trim() || undefined;

    forkJoin({
      orders: this.api.get<RawOrder[]>(API_PATHS.ordersHistory, { symbol, limit: ORDERS_FETCH_LIMIT }).pipe(
        tap((rows) => this._orders.set(rows.map(toOrder))),
        catchError((err: ApiError) => {
          this.logger.warn('OrderCenterService: failed to load orders', { status: err.status });
          this.error.set('Failed to load orders. Please try again.');
          return of(undefined);
        }),
      ),
      executionSample: this.api.get<RawExecutionHistoryResponse>(API_PATHS.executionHistory, { limit: EXECUTION_SAMPLE_LIMIT }).pipe(
        tap((response) => this._executionSample.set(response.history.map(toExecutionDetail))),
        catchError((err: ApiError) => {
          this.logger.warn('OrderCenterService: failed to load execution sample', { status: err.status });
          return of(undefined);
        }),
      ),
      brokerMode: this.api.get<BrokerModeStatus>(API_PATHS.brokerMode).pipe(
        tap((mode) => this._brokerMode.set(mode)),
        catchError((err: ApiError) => {
          this.logger.warn('OrderCenterService: failed to load broker mode', { status: err.status });
          return of(undefined);
        }),
      ),
    })
      .pipe(finalize(() => this.loading.set(false)))
      .subscribe(() => this.lastRefreshedAt.set(new Date()));
  }

  setFilters(filters: OrderFilters): void {
    const symbolChanged = filters.symbol !== this._filters().symbol;
    this._filters.set(filters);
    if (symbolChanged) this.refresh();
  }

  select(orderId: string | null): void {
    this._selectedOrderId.set(orderId);
    this._enrichment.set(notAttemptedEnrichment());
  }

  clearEnrichment(): void {
    this._enrichment.set(notAttemptedEnrichment());
  }

  /** Fetches the full, unbounded `/execution/orders` set and scans for an exact `broker_order_id` match — see class docstring for why this, not `/execution/{trade_id}`, is the entry point. */
  loadEnrichmentFor(order: Order): void {
    this.enrichmentLoading.set(true);
    this.api
      .get<RawExecutionHistoryResponse>(API_PATHS.executionOrders)
      .pipe(finalize(() => this.enrichmentLoading.set(false)))
      .subscribe({
        next: (response) => {
          const executions = response.history.map(toExecutionDetail);
          this._enrichment.set(findByBrokerOrderId(order, executions));
        },
        error: (err: ApiError) => {
          this.logger.warn('OrderCenterService: failed to load execution orders for enrichment', { status: err.status });
          this.notifications.error('Failed to check execution status for this order.');
        },
      });
  }

  /** Cheap recheck once a `trade_id` is already known from a prior `loadEnrichmentFor()` match. */
  recheckEnrichment(tradeId: string): void {
    this.enrichmentLoading.set(true);
    this.api
      .get<RawExecutionDetail>(`${API_PATHS.execution}/${tradeId}`)
      .pipe(finalize(() => this.enrichmentLoading.set(false)))
      .subscribe({
        next: (raw) => this._enrichment.set({ matchType: 'exact-broker-order-id', detail: toExecutionDetail(raw) }),
        error: (err: ApiError) => {
          this.logger.warn('OrderCenterService: recheck failed', { tradeId, status: err.status });
          if (err.status === 404) {
            this._enrichment.set({ matchType: 'not-found', detail: null });
          } else {
            this.notifications.error('Failed to recheck execution status.');
          }
        },
      });
  }

  ensureAuditEntriesLoaded(): void {
    if (this.auditLoaded) return;
    this.auditLoaded = true;
    this.reloadAuditEntries();
  }

  reloadAuditEntries(): void {
    this.auditLoading.set(true);
    this.api
      .get<AuditLogEntry[]>(API_PATHS.auditLogs, { entity_type: 'Order', limit: AUDIT_LOGS_FETCH_LIMIT })
      .pipe(finalize(() => this.auditLoading.set(false)))
      .subscribe({
        next: (entries) => this._auditEntries.set(entries),
        error: (err: ApiError) => {
          this.logger.warn('OrderCenterService: failed to load order audit entries', { status: err.status });
          this.notifications.error('Failed to load the audit trail.');
        },
      });
  }

  /**
   * Posts `{trade_id}` to `POST /execution/cancel`. No optimistic
   * update. On success, refreshes `orders`/`executionSample` and shows
   * a toast. On error (e.g. the backend decides the order is no longer
   * cancellable — a real 400 is possible even for a status this
   * service's own `isCancellable()` considered eligible), shows the
   * backend's real error message and leaves state untouched so the
   * caller's confirm dialog can stay open.
   */
  cancelOrder(tradeId: string): Observable<ExecutionDetail> {
    return this.api.post<RawExecutionDetail>(API_PATHS.executionCancel, { trade_id: tradeId }).pipe(
      map(toExecutionDetail),
      tap(() => {
        this.notifications.success('Cancel request sent.');
        this.refresh();
      }),
      catchError((err: ApiError) => {
        this.logger.warn('OrderCenterService: cancel failed', { tradeId, status: err.status });
        this.notifications.error(err.message || 'Failed to cancel order.');
        throw err;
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
