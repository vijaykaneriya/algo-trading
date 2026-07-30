import { TestBed, fakeAsync, tick } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';

import { API_PATHS } from '@core/constants/api-paths.constants';
import { provideTestAppEnvironment } from '@core/testing/app-environment.testing';

import { DecisionService } from '@features/decision-center/services/decision.service';
import { buildRawDecision, buildRawExecutionResult, buildRawRiskDecision } from '@features/decision-center/testing/decision.testing';
import type { RawDecisionConfig, RawDecisionCurrentResponse, RawDecisionHistoryResponse } from '@features/decision-center/models/decision.model';
import type { RawRiskHistoryResponse } from '@features/decision-center/models/risk-evaluation.model';
import type { RawExecutionHistoryResponse } from '@features/decision-center/models/execution-readiness.model';

const CONFIG_RESPONSE: RawDecisionConfig = {
  min_confidence_score: 0.5,
  cooldown_seconds: 60,
  duplicate_window_seconds: 30,
  allowed_sessions: ['MORNING'],
  max_pending_decisions: 5,
  stale_data_max_age_seconds: 10,
  decision_cache_ttl_seconds: 120,
  history_max_size: 100,
  weight_strategy_confidence: 0.4,
  weight_scanner_score: 0.3,
  weight_context_score: 0.2,
  weight_data_freshness: 0.1,
};

function setup() {
  TestBed.configureTestingModule({
    providers: [provideTestAppEnvironment(), provideHttpClient(), provideHttpClientTesting(), provideRouter([]), DecisionService],
  });
  const service = TestBed.inject(DecisionService);
  const httpMock = TestBed.inject(HttpTestingController);
  httpMock.expectOne((r) => r.url === API_PATHS.decisionConfig).flush(CONFIG_RESPONSE);
  return { service, httpMock };
}

function flushHistory(httpMock: HttpTestingController, response: RawDecisionCurrentResponse, history: RawDecisionHistoryResponse): void {
  httpMock.expectOne((r) => r.url === API_PATHS.decisionCurrent).flush(response);
  httpMock.expectOne((r) => r.url === API_PATHS.decisionHistory).flush(history);
}

describe('DecisionService', () => {
  it('loads decision config on construction', () => {
    const { service } = setup();
    expect(service.config()?.minConfidenceScore).toBe(0.5);
  });

  it('refresh() populates current and history', () => {
    const { service, httpMock } = setup();
    service.refresh();
    expect(service.loading()).toBe(true);
    flushHistory(httpMock, { decision: buildRawDecision() }, { count: 1, history: [buildRawDecision()] });
    expect(service.loading()).toBe(false);
    expect(service.current()?.instrument).toBe('NIFTY-25JUL26-24000-CE');
    expect(service.history().length).toBe(1);
    expect(service.lastRefreshedAt()).not.toBeNull();
  });

  it('a failing history request sets an error without crashing', () => {
    const { service, httpMock } = setup();
    service.refresh();
    httpMock.expectOne((r) => r.url === API_PATHS.decisionCurrent).flush({ decision: null });
    httpMock.expectOne((r) => r.url === API_PATHS.decisionHistory).flush('error', { status: 500, statusText: 'Server Error' });
    expect(service.error()).not.toBeNull();
    expect(service.loading()).toBe(false);
  });

  it('filteredHistory reflects setFilters()', () => {
    const { service, httpMock } = setup();
    service.refresh();
    flushHistory(
      httpMock,
      { decision: null },
      {
        count: 2,
        history: [buildRawDecision({ instrument: 'A', status: 'APPROVED' }), buildRawDecision({ instrument: 'B', status: 'REJECTED' })],
      },
    );

    service.setFilters({ statuses: ['APPROVED'], strategyName: null, underlying: null, search: '' });
    expect(service.filteredHistory().length).toBe(1);
    expect(service.filteredHistory()[0].instrument).toBe('A');
  });

  it('auto-poll re-fetches on the configured interval, and ngOnDestroy stops it', fakeAsync(() => {
    const { service, httpMock } = setup();
    service.pollIntervalMs.set(5000);
    TestBed.flushEffects();

    tick(5000);
    flushHistory(httpMock, { decision: null }, { count: 0, history: [] });

    tick(5000);
    flushHistory(httpMock, { decision: null }, { count: 0, history: [] });

    service.ngOnDestroy();
    tick(10000);
    expect(() => httpMock.verify()).not.toThrow();
  }));

  it('ensureRiskHistoryLoaded() fetches risk history only once', () => {
    const { service, httpMock } = setup();
    service.ensureRiskHistoryLoaded();
    const response: RawRiskHistoryResponse = { count: 1, history: [buildRawRiskDecision()] };
    httpMock.expectOne((r) => r.url === API_PATHS.riskHistory).flush(response);
    expect(service.riskHistory().length).toBe(1);

    service.ensureRiskHistoryLoaded();
    httpMock.expectNone((r) => r.url === API_PATHS.riskHistory);
  });

  it('ensureExecutionHistoryLoaded() fetches execution history only once', () => {
    const { service, httpMock } = setup();
    service.ensureExecutionHistoryLoaded();
    const response: RawExecutionHistoryResponse = { count: 1, history: [buildRawExecutionResult()] };
    httpMock.expectOne((r) => r.url === API_PATHS.executionHistory).flush(response);
    expect(service.executionHistory().length).toBe(1);

    service.ensureExecutionHistoryLoaded();
    httpMock.expectNone((r) => r.url === API_PATHS.executionHistory);
  });

  it('correlatedRisk recomputes once risk history is loaded for the selected decision', () => {
    const { service, httpMock } = setup();
    service.refresh();
    const decision = buildRawDecision({ status: 'APPROVED', instrument: 'X', decision_timestamp: '2026-07-25T10:00:00Z' });
    flushHistory(httpMock, { decision: null }, { count: 1, history: [decision] });
    service.select('X::2026-07-25T10:00:00.000Z');

    expect(service.correlatedRisk().matchType).toBe('not-found');

    service.ensureRiskHistoryLoaded();
    const risk = buildRawRiskDecision({ timestamp: '2026-07-25T10:00:03Z' });
    httpMock.expectOne((r) => r.url === API_PATHS.riskHistory).flush({ count: 1, history: [risk] });

    expect(service.correlatedRisk().matchType).toBe('time-only');
  });

  it('ensureStrategySnapshotLoaded() fetches once per strategy name, and re-fetches for a different name', () => {
    const { service, httpMock } = setup();

    service.ensureStrategySnapshotLoaded('Demo');
    httpMock.expectOne((r) => r.url === `${API_PATHS.strategies}/Demo`).flush({
      id: '1', name: 'Demo', description: null, category: 'general', version: '1.0.0', owner: null,
      status: 'RUNNING', health: 'HEALTHY', is_registered: true,
      config: { priority: 0, max_positions: 1, max_trades_per_day: 5, trading_session: 'ANY', risk_profile: 'STANDARD', cooldown_seconds: 300, execution_mode: 'PAPER' },
      created_at: '2026-07-24T10:00:00Z', updated_at: '2026-07-24T10:00:00Z',
    });
    expect(service.strategySnapshot()?.name).toBe('Demo');

    service.ensureStrategySnapshotLoaded('Demo');
    httpMock.expectNone((r) => r.url === `${API_PATHS.strategies}/Demo`);

    service.ensureStrategySnapshotLoaded('Other');
    httpMock.expectOne((r) => r.url === `${API_PATHS.strategies}/Other`).flush({
      id: '2', name: 'Other', description: null, category: 'general', version: '1.0.0', owner: null,
      status: 'DISABLED', health: 'OFFLINE', is_registered: false,
      config: { priority: 0, max_positions: 1, max_trades_per_day: 5, trading_session: 'ANY', risk_profile: 'STANDARD', cooldown_seconds: 300, execution_mode: 'PAPER' },
      created_at: '2026-07-24T10:00:00Z', updated_at: '2026-07-24T10:00:00Z',
    });
    expect(service.strategySnapshot()?.name).toBe('Other');
  });
});
