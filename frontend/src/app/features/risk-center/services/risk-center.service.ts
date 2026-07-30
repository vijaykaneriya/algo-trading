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
import type { BrokerPosition, Wallet } from '@features/dashboard/models/broker.model';

import {
  AUDIT_LOGS_FETCH_LIMIT,
  DEFAULT_POLL_INTERVAL_MS,
  MIN_POLL_INTERVAL_MS,
  RISK_HISTORY_POLL_LIMIT,
} from '@features/risk-center/risk-center.constants';
import type { RawRiskConfig, RiskConfig } from '@features/risk-center/models/risk-config.model';
import { toRawRiskConfigUpdateRequest, toRiskConfig } from '@features/risk-center/models/risk-config.model';
import type { RawRiskLimitsResponse, RiskLimitsSnapshot } from '@features/risk-center/models/risk-limits.model';
import { toRiskLimitsSnapshot } from '@features/risk-center/models/risk-limits.model';
import type { RiskViolationFilters } from '@features/risk-center/models/risk-violation-filters.model';
import { emptyRiskViolationFilters } from '@features/risk-center/models/risk-violation-filters.model';
import type { RawRiskStatus, RiskEngineStatus } from '@features/risk-center/models/risk-status.model';
import { toRiskEngineStatus } from '@features/risk-center/models/risk-status.model';
import { aggregateExposure } from '@features/risk-center/utils/risk-exposure.util';
import { computeMarginUtilization } from '@features/risk-center/utils/risk-margin.util';
import { riskLevelFromScore } from '@features/risk-center/utils/risk-level.util';
import type { RiskLevel } from '@features/risk-center/utils/risk-level.util';

import type { RawRiskDecision, RawRiskHistoryResponse, RiskEvaluation } from '@features/decision-center/models/risk-evaluation.model';
import { toRiskEvaluation } from '@features/decision-center/models/risk-evaluation.model';

/**
 * Route-scoped (provided in `RiskCenterComponent`'s own `providers:
 * [...]`, same reasoning as `DecisionService`/`StrategyService`).
 *
 * **No `RealtimeService` injected.** `'risk'` is a valid string in
 * `RealtimeEventCategory`'s type union, but grepping every
 * `ConnectionManager`/broadcast call site in the backend confirms
 * nothing ever sends to it — only `'strategy'` and `'market'` are ever
 * broadcast. The category *compiling* is not evidence it's live. Polling
 * is the only "live-ish" mechanism here, same `effect()` + `setInterval`
 * pattern as `DecisionService`.
 *
 * **`submitConfigUpdate()` must never be wired to a bare "Save" click.**
 * `POST /risk/config` mutates a shared in-memory config immediately, with
 * zero audit call and no dry-run/rollback — the UI layer (Configuration
 * tab) is responsible for gating this behind an explicit confirm dialog
 * with a before/after diff. This service does not enforce that itself,
 * it only refuses to make the call easy to trigger accidentally (no
 * optimistic update, no implicit retry).
 *
 * **Zero calls to `POST /risk/validate`** — that endpoint fires real
 * rule side effects (counters), so a speculative "what-if" button would
 * corrupt the very state this feature exists to observe. Same reasoning
 * as `DecisionService` never calling `POST /decision/evaluate`.
 */
@Injectable()
export class RiskCenterService implements OnDestroy {
  private readonly api = inject(ApiService);
  private readonly logger = inject(LoggerService);
  private readonly notifications = inject(NotificationService);

  private readonly _status = signal<RiskEngineStatus | null>(null);
  readonly status = this._status.asReadonly();

  private readonly _wallet = signal<Wallet | null>(null);
  readonly wallet = this._wallet.asReadonly();

  private readonly _positions = signal<BrokerPosition[]>([]);
  readonly positions = this._positions.asReadonly();

  private readonly _limits = signal<RiskLimitsSnapshot | null>(null);
  readonly limits = this._limits.asReadonly();

  private readonly _recentRiskHistory = signal<RiskEvaluation[]>([]);
  readonly recentRiskHistory = this._recentRiskHistory.asReadonly();

  readonly loading = signal(false);
  readonly error = signal<string | null>(null);
  readonly lastRefreshedAt = signal<Date | null>(null);

  private readonly _filters = signal<RiskViolationFilters>(emptyRiskViolationFilters());
  readonly filters = this._filters.asReadonly();

  private readonly _violations = signal<RiskEvaluation[]>([]);
  readonly violations = this._violations.asReadonly();
  readonly violationsLoading = signal(false);
  private violationsLoaded = false;

  private readonly _auditEntries = signal<AuditLogEntry[]>([]);
  readonly auditEntries = this._auditEntries.asReadonly();
  readonly auditLoading = signal(false);
  private auditLoaded = false;

  /** Deliberately NOT shared with `status().config` — re-fetched fresh on every Configuration tab activation, so a background poll tick can never silently clobber an operator's in-progress unsaved edits. */
  private readonly _editableConfig = signal<RiskConfig | null>(null);
  readonly editableConfig = this._editableConfig.asReadonly();
  readonly editableConfigLoading = signal(false);

  readonly autoPollEnabled = signal(true);
  readonly pollIntervalMs = signal(DEFAULT_POLL_INTERVAL_MS);

  private timerId: ReturnType<typeof setInterval> | null = null;

  readonly filteredViolations = computed(() => {
    const filters = this._filters();
    const search = filters.search.trim().toLowerCase();
    return this._violations().filter((v) => {
      if (filters.rule && v.rule !== filters.rule) return false;
      if (search) {
        const haystack = `${v.rule ?? ''} ${v.reason ?? ''}`.toLowerCase();
        if (!haystack.includes(search)) return false;
      }
      return true;
    });
  });

  readonly distinctViolationRules = computed(() => [...new Set(this._violations().map((v) => v.rule).filter((r): r is string => r !== null))].sort());

  readonly exposure = computed(() => aggregateExposure(this._positions()));

  readonly marginUtilization = computed(() => {
    const wallet = this._wallet();
    return wallet ? computeMarginUtilization(wallet) : null;
  });

  readonly riskLevel = computed<RiskLevel | null>(() => {
    const latest = this._recentRiskHistory()[0];
    return latest ? riskLevelFromScore(latest.riskScore) : null;
  });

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

    forkJoin({
      status: this.api.get<RawRiskStatus>(API_PATHS.riskStatus).pipe(
        tap((raw) => this._status.set(toRiskEngineStatus(raw))),
        catchError((err: ApiError) => {
          this.logger.warn('RiskCenterService: failed to load risk status', { status: err.status });
          this.error.set('Failed to load risk status. Please try again.');
          return of(undefined);
        }),
      ),
      wallet: this.api.get<Wallet>(API_PATHS.brokerWallet).pipe(
        tap((wallet) => this._wallet.set(wallet)),
        catchError((err: ApiError) => {
          this.logger.warn('RiskCenterService: failed to load wallet', { status: err.status });
          this.error.set('Failed to load margin/wallet data. Please try again.');
          return of(undefined);
        }),
      ),
      positions: this.api.get<BrokerPosition[]>(API_PATHS.brokerOpenPositions).pipe(
        tap((positions) => this._positions.set(positions)),
        catchError((err: ApiError) => {
          this.logger.warn('RiskCenterService: failed to load open positions', { status: err.status });
          this.error.set('Failed to load open positions. Please try again.');
          return of(undefined);
        }),
      ),
      limits: this.api.get<RawRiskLimitsResponse>(API_PATHS.riskLimits).pipe(
        tap((raw) => this._limits.set(toRiskLimitsSnapshot(raw))),
        catchError((err: ApiError) => {
          this.logger.warn('RiskCenterService: failed to load risk limits', { status: err.status });
          this.error.set('Failed to load risk limits. Please try again.');
          return of(undefined);
        }),
      ),
      recentRiskHistory: this.api.get<RawRiskHistoryResponse>(API_PATHS.riskHistory, { limit: RISK_HISTORY_POLL_LIMIT }).pipe(
        tap((response) => this._recentRiskHistory.set(response.history.map(toRiskEvaluation))),
        catchError((err: ApiError) => {
          this.logger.warn('RiskCenterService: failed to load recent risk history', { status: err.status });
          return of(undefined);
        }),
      ),
    })
      .pipe(finalize(() => this.loading.set(false)))
      .subscribe(() => this.lastRefreshedAt.set(new Date()));
  }

  setFilters(filters: RiskViolationFilters): void {
    this._filters.set(filters);
  }

  ensureViolationsLoaded(): void {
    if (this.violationsLoaded) return;
    this.violationsLoaded = true;
    this.reloadViolations();
  }

  reloadViolations(): void {
    this.violationsLoading.set(true);
    this.api
      .get<RawRiskDecision[]>(API_PATHS.riskViolations)
      .pipe(finalize(() => this.violationsLoading.set(false)))
      .subscribe({
        next: (rows) => this._violations.set(rows.map(toRiskEvaluation)),
        error: (err: ApiError) => {
          this.logger.warn('RiskCenterService: failed to load violations', { status: err.status });
          this.notifications.error('Failed to load risk violations.');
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
      .get<AuditLogEntry[]>(API_PATHS.auditLogs, { entity_type: 'RiskEvent', limit: AUDIT_LOGS_FETCH_LIMIT })
      .pipe(finalize(() => this.auditLoading.set(false)))
      .subscribe({
        next: (entries) => this._auditEntries.set(entries),
        error: (err: ApiError) => {
          this.logger.warn('RiskCenterService: failed to load risk audit entries', { status: err.status });
          this.notifications.error('Failed to load the audit trail.');
        },
      });
  }

  /** Always re-fetches — deliberately not once-and-cached, see class docstring. */
  ensureConfigLoaded(): void {
    this.editableConfigLoading.set(true);
    this.api
      .get<RawRiskConfig>(API_PATHS.riskConfig)
      .pipe(finalize(() => this.editableConfigLoading.set(false)))
      .subscribe({
        next: (raw) => this._editableConfig.set(toRiskConfig(raw)),
        error: (err: ApiError) => {
          this.logger.warn('RiskCenterService: failed to load risk config', { status: err.status });
          this.notifications.error('Failed to load risk configuration.');
        },
      });
  }

  /**
   * Posts ONLY the diffed fields. No optimistic update. On success,
   * updates `editableConfig` from the server's response and immediately
   * triggers an out-of-band `refresh()` so `status().config` reflects
   * the change without waiting for the next poll tick. On error, leaves
   * `editableConfig` untouched so the operator doesn't lose their edits.
   *
   * Callers (the Configuration tab) MUST gate this behind an explicit
   * confirm dialog — see class docstring.
   */
  submitConfigUpdate(diff: Partial<RiskConfig>): Observable<RiskConfig> {
    const body = toRawRiskConfigUpdateRequest(diff);
    return this.api.post<RawRiskConfig>(API_PATHS.riskConfig, body).pipe(
      map(toRiskConfig),
      tap((config) => {
        this._editableConfig.set(config);
        this.notifications.success('Risk configuration updated.');
        this.refresh();
      }),
      catchError((err: ApiError) => {
        this.logger.warn('RiskCenterService: config update failed', { status: err.status });
        this.notifications.error(err.message || 'Failed to update risk configuration.');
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
