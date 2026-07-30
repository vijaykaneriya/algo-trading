import type { OnDestroy } from '@angular/core';
import { Injectable, computed, effect, inject, signal } from '@angular/core';
import { catchError, finalize, forkJoin, of, tap } from 'rxjs';

import { ApiService } from '@core/api/api.service';
import { LoggerService } from '@core/services/logger.service';
import { NotificationService } from '@core/services/notification.service';
import { API_PATHS } from '@core/constants/api-paths.constants';
import type { ApiError } from '@core/models/api-error.model';
import type { AuditLogEntry } from '@features/dashboard/models/audit-log.model';

import {
  DEFAULT_POLL_INTERVAL_MS,
  EXECUTION_CORRELATION_WINDOW_SECONDS,
  EXECUTION_HISTORY_FETCH_LIMIT,
  AUDIT_LOGS_FETCH_LIMIT,
  HISTORY_FETCH_LIMIT,
  MIN_POLL_INTERVAL_MS,
  RISK_CORRELATION_WINDOW_SECONDS,
  RISK_HISTORY_FETCH_LIMIT,
} from '@features/decision-center/decision-center.constants';
import type {
  Decision,
  DecisionConfig,
  RawDecisionConfig,
  RawDecisionCurrentResponse,
  RawDecisionHistoryResponse,
} from '@features/decision-center/models/decision.model';
import { toDecision, toDecisionConfig, toDecisionKey } from '@features/decision-center/models/decision.model';
import type { DecisionCorrelation, TimelineEntry } from '@features/decision-center/models/decision-row.model';
import type { DecisionFilters } from '@features/decision-center/models/decision-filters.model';
import { emptyDecisionFilters } from '@features/decision-center/models/decision-filters.model';
import type { DecisionSummaryMetrics } from '@features/decision-center/models/decision-summary.model';
import type { ExecutionResult, RawExecutionHistoryResponse } from '@features/decision-center/models/execution-readiness.model';
import { toExecutionResult } from '@features/decision-center/models/execution-readiness.model';
import type { RawRiskHistoryResponse, RiskEvaluation } from '@features/decision-center/models/risk-evaluation.model';
import { toRiskEvaluation } from '@features/decision-center/models/risk-evaluation.model';
import { findExecutionCorrelation, findRiskCorrelation } from '@features/decision-center/utils/decision-correlation.util';
import { computeSummary } from '@features/decision-center/utils/decision-summary.util';
import type { RawStrategy, Strategy } from '@features/strategy/models/strategy.model';
import { toStrategy } from '@features/strategy/models/strategy.model';

/**
 * Route-scoped (provided in `DecisionCenterComponent`'s own `providers:
 * [...]`, same reasoning as `StrategyService`/`MarketWatchService`).
 *
 * **This is the first route-scoped service in the app that injects no
 * `RealtimeService` at all.** There is no `'decision'` WebSocket category
 * — grepping every `ConnectionManager`/broadcast call site in the backend
 * confirms nothing publishes decision, risk, or execution events in real
 * time (only `'strategy'` and `'market'` are ever broadcast). Per the
 * approved "frontend-only, honest gaps" scope, nothing is added to
 * `RealtimeEventCategory` in this pass, since there would be nothing to
 * receive on it. Live-ish updates come purely from polling
 * `decision/current` + `decision/history` on a timer — the same
 * `effect()` + `setInterval` pattern `MarketWatchService` uses for its
 * own auto-refresh.
 *
 * **Zero mutating methods.** This service never calls `POST
 * /decision/evaluate` or writes decision config — the frontend visualizes
 * and audits, it never decides. Risk/Execution/Audit history are fetched
 * lazily (only when their detail tab is first opened) and are never part
 * of the poll, so opening the detail dialog doesn't trigger three more
 * network calls every `DEFAULT_POLL_INTERVAL_MS`.
 */
@Injectable()
export class DecisionService implements OnDestroy {
  private readonly api = inject(ApiService);
  private readonly logger = inject(LoggerService);
  private readonly notifications = inject(NotificationService);

  private readonly _current = signal<Decision | null>(null);
  readonly current = this._current.asReadonly();

  private readonly _history = signal<Decision[]>([]);
  readonly history = this._history.asReadonly();

  readonly loading = signal(false);
  readonly historyLoading = signal(false);
  readonly error = signal<string | null>(null);
  readonly lastRefreshedAt = signal<Date | null>(null);

  private readonly _config = signal<DecisionConfig | null>(null);
  readonly config = this._config.asReadonly();
  readonly configLoading = signal(false);

  private readonly _filters = signal<DecisionFilters>(emptyDecisionFilters());
  readonly filters = this._filters.asReadonly();

  private readonly _selectedKey = signal<string | null>(null);
  readonly selectedKey = this._selectedKey.asReadonly();

  private readonly _riskHistory = signal<RiskEvaluation[]>([]);
  readonly riskHistory = this._riskHistory.asReadonly();
  readonly riskHistoryLoading = signal(false);
  private riskHistoryLoaded = false;

  private readonly _executionHistory = signal<ExecutionResult[]>([]);
  readonly executionHistory = this._executionHistory.asReadonly();
  readonly executionHistoryLoading = signal(false);
  private executionHistoryLoaded = false;

  private readonly _auditEntries = signal<AuditLogEntry[]>([]);
  readonly auditEntries = this._auditEntries.asReadonly();
  readonly auditLoading = signal(false);
  private auditLoaded = false;

  /** Strategy tab cross-link — the strategy's *current* state, not a snapshot at decision time (no such snapshot exists). */
  private readonly _strategySnapshot = signal<Strategy | null>(null);
  readonly strategySnapshot = this._strategySnapshot.asReadonly();
  readonly strategySnapshotLoading = signal(false);
  private strategySnapshotName: string | null = null;

  readonly autoPollEnabled = signal(true);
  readonly pollIntervalMs = signal(DEFAULT_POLL_INTERVAL_MS);

  private timerId: ReturnType<typeof setInterval> | null = null;

  readonly filteredHistory = computed(() => {
    const filters = this._filters();
    const search = filters.search.trim().toLowerCase();
    return this._history().filter((d) => {
      if (filters.statuses.length > 0 && !filters.statuses.includes(d.status)) return false;
      if (filters.strategyName && d.strategyName !== filters.strategyName) return false;
      if (filters.underlying && d.underlying !== filters.underlying) return false;
      if (search) {
        const haystack = `${d.instrument} ${d.underlying} ${d.strategyName}`.toLowerCase();
        if (!haystack.includes(search)) return false;
      }
      return true;
    });
  });

  readonly distinctStrategyNames = computed(() => [...new Set(this._history().map((d) => d.strategyName))].sort());
  readonly distinctUnderlyings = computed(() => [...new Set(this._history().map((d) => d.underlying))].sort());

  readonly selectedDecision = computed(() => {
    const key = this._selectedKey();
    if (!key) return null;
    const current = this._current();
    if (current && toDecisionKey(current) === key) return current;
    return this._history().find((d) => toDecisionKey(d) === key) ?? null;
  });

  readonly summary = computed<DecisionSummaryMetrics>(() => computeSummary(this._history()));

  readonly correlatedRisk = computed<DecisionCorrelation<RiskEvaluation>>(() => {
    const decision = this.selectedDecision();
    if (!decision) {
      return { matchType: 'not-attempted', windowSeconds: RISK_CORRELATION_WINDOW_SECONDS, result: null };
    }
    return findRiskCorrelation(decision, this._riskHistory(), RISK_CORRELATION_WINDOW_SECONDS);
  });

  readonly correlatedExecution = computed<DecisionCorrelation<ExecutionResult>>(() => {
    const decision = this.selectedDecision();
    if (!decision) {
      return { matchType: 'not-attempted', windowSeconds: EXECUTION_CORRELATION_WINDOW_SECONDS, result: null };
    }
    return findExecutionCorrelation(decision, this._executionHistory(), EXECUTION_CORRELATION_WINDOW_SECONDS);
  });

  readonly timelineEntries = computed<TimelineEntry[]>(() => {
    const decision = this.selectedDecision();
    if (!decision) return [];

    const entries: TimelineEntry[] = [
      { kind: 'decision', timestamp: decision.decisionTimestamp, label: 'Decision generated', matchType: 'not-attempted', data: decision },
    ];

    const risk = this.correlatedRisk();
    if (risk.result) {
      entries.push({
        kind: 'risk',
        timestamp: risk.result.timestamp,
        label: risk.result.allowed ? 'Risk approved' : 'Risk rejected',
        matchType: risk.matchType,
        data: risk.result,
      });
    }

    const execution = this.correlatedExecution();
    if (execution.result) {
      entries.push({
        kind: 'execution',
        timestamp: execution.result.submittedAt ?? decision.decisionTimestamp,
        label: `Execution ${execution.result.phase.toLowerCase()}`,
        matchType: execution.matchType,
        data: execution.result,
      });
    }

    return entries.sort((a, b) => a.timestamp.getTime() - b.timestamp.getTime());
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

    this.loadConfig();
  }

  ngOnDestroy(): void {
    this.stopTimer();
  }

  refresh(): void {
    this.loading.set(true);
    this.historyLoading.set(true);
    this.error.set(null);

    forkJoin({
      current: this.api.get<RawDecisionCurrentResponse>(API_PATHS.decisionCurrent).pipe(
        tap((response) => this._current.set(response.decision ? toDecision(response.decision) : null)),
        catchError((err: ApiError) => {
          this.logger.warn('DecisionService: failed to load current decision', { status: err.status });
          this.error.set('Failed to load the current decision. Please try again.');
          return of(undefined);
        }),
      ),
      history: this.api.get<RawDecisionHistoryResponse>(API_PATHS.decisionHistory, { limit: HISTORY_FETCH_LIMIT }).pipe(
        tap((response) => this._history.set(response.history.map(toDecision))),
        catchError((err: ApiError) => {
          this.logger.warn('DecisionService: failed to load decision history', { status: err.status });
          this.error.set('Failed to load decision history. Please try again.');
          return of(undefined);
        }),
      ),
    })
      .pipe(
        finalize(() => {
          this.loading.set(false);
          this.historyLoading.set(false);
        }),
      )
      .subscribe(() => this.lastRefreshedAt.set(new Date()));
  }

  loadConfig(): void {
    this.configLoading.set(true);
    this.api
      .get<RawDecisionConfig>(API_PATHS.decisionConfig)
      .pipe(finalize(() => this.configLoading.set(false)))
      .subscribe({
        next: (raw) => this._config.set(toDecisionConfig(raw)),
        error: (err: ApiError) => this.logger.warn('DecisionService: failed to load decision config', { status: err.status }),
      });
  }

  select(key: string | null): void {
    this._selectedKey.set(key);
  }

  setFilters(filters: DecisionFilters): void {
    this._filters.set(filters);
  }

  ensureRiskHistoryLoaded(): void {
    if (this.riskHistoryLoaded) return;
    this.riskHistoryLoaded = true;
    this.reloadRiskHistory();
  }

  reloadRiskHistory(): void {
    this.riskHistoryLoading.set(true);
    this.api
      .get<RawRiskHistoryResponse>(API_PATHS.riskHistory, { limit: RISK_HISTORY_FETCH_LIMIT })
      .pipe(finalize(() => this.riskHistoryLoading.set(false)))
      .subscribe({
        next: (response) => this._riskHistory.set(response.history.map(toRiskEvaluation)),
        error: (err: ApiError) => {
          this.logger.warn('DecisionService: failed to load risk history', { status: err.status });
          this.notifications.error('Failed to load risk history.');
        },
      });
  }

  ensureExecutionHistoryLoaded(): void {
    if (this.executionHistoryLoaded) return;
    this.executionHistoryLoaded = true;
    this.reloadExecutionHistory();
  }

  reloadExecutionHistory(): void {
    this.executionHistoryLoading.set(true);
    this.api
      .get<RawExecutionHistoryResponse>(API_PATHS.executionHistory, { limit: EXECUTION_HISTORY_FETCH_LIMIT })
      .pipe(finalize(() => this.executionHistoryLoading.set(false)))
      .subscribe({
        next: (response) => this._executionHistory.set(response.history.map(toExecutionResult)),
        error: (err: ApiError) => {
          this.logger.warn('DecisionService: failed to load execution history', { status: err.status });
          this.notifications.error('Failed to load execution history.');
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
      .get<AuditLogEntry[]>(API_PATHS.auditLogs, { entity_type: 'Decision', limit: AUDIT_LOGS_FETCH_LIMIT })
      .pipe(finalize(() => this.auditLoading.set(false)))
      .subscribe({
        next: (entries) => this._auditEntries.set(entries),
        error: (err: ApiError) => {
          this.logger.warn('DecisionService: failed to load decision audit entries', { status: err.status });
          this.notifications.error('Failed to load the audit trail.');
        },
      });
  }

  ensureStrategySnapshotLoaded(strategyName: string): void {
    if (this.strategySnapshotName === strategyName) return;
    this.strategySnapshotName = strategyName;
    this._strategySnapshot.set(null);
    this.strategySnapshotLoading.set(true);
    this.api
      .get<RawStrategy>(`${API_PATHS.strategies}/${strategyName}`)
      .pipe(finalize(() => this.strategySnapshotLoading.set(false)))
      .subscribe({
        next: (raw) => this._strategySnapshot.set(toStrategy(raw)),
        error: (err: ApiError) => {
          this.logger.warn('DecisionService: failed to load strategy snapshot', { strategyName, status: err.status });
          this.notifications.error(`Failed to load current state for strategy '${strategyName}'.`);
        },
      });
  }

  private stopTimer(): void {
    if (this.timerId !== null) {
      clearInterval(this.timerId);
      this.timerId = null;
    }
  }
}
