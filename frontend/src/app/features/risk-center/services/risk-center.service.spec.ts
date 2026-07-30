import { TestBed, fakeAsync, tick } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';

import { API_PATHS } from '@core/constants/api-paths.constants';
import { provideTestAppEnvironment } from '@core/testing/app-environment.testing';

import { RiskCenterService } from '@features/risk-center/services/risk-center.service';
import {
  buildBrokerPosition,
  buildRawRiskConfig,
  buildRawRiskLimits,
  buildRawRiskStatus,
  buildWallet,
} from '@features/risk-center/testing/risk-center.testing';
import type { RawRiskDecision } from '@features/decision-center/models/risk-evaluation.model';

function setup() {
  TestBed.configureTestingModule({
    providers: [provideTestAppEnvironment(), provideHttpClient(), provideHttpClientTesting(), provideRouter([]), RiskCenterService],
  });
  const service = TestBed.inject(RiskCenterService);
  const httpMock = TestBed.inject(HttpTestingController);
  return { service, httpMock };
}

function flushRefresh(httpMock: HttpTestingController): void {
  httpMock.expectOne((r) => r.url === API_PATHS.riskStatus).flush(buildRawRiskStatus());
  httpMock.expectOne((r) => r.url === API_PATHS.brokerWallet).flush(buildWallet());
  httpMock.expectOne((r) => r.url === API_PATHS.brokerOpenPositions).flush([buildBrokerPosition()]);
  httpMock.expectOne((r) => r.url === API_PATHS.riskLimits).flush(buildRawRiskLimits());
  httpMock.expectOne((r) => r.url === API_PATHS.riskHistory).flush({ count: 0, history: [] });
}

describe('RiskCenterService', () => {
  it('starts empty, not loading, with no HTTP calls until refresh() is called', () => {
    const { service, httpMock } = setup();
    expect(service.status()).toBeNull();
    expect(service.loading()).toBe(false);
    httpMock.verify();
  });

  it('refresh() populates status/wallet/positions/limits from all 5 endpoints', () => {
    const { service, httpMock } = setup();
    service.refresh();
    expect(service.loading()).toBe(true);
    flushRefresh(httpMock);

    expect(service.loading()).toBe(false);
    expect(service.status()?.marketOpen).toBe(true);
    expect(service.wallet()?.net_worth).toBeGreaterThan(0);
    expect(service.positions().length).toBe(1);
    expect(service.limits()).not.toBeNull();
    expect(service.lastRefreshedAt()).not.toBeNull();
  });

  it('a failing status request does not block wallet/positions/limits from populating', () => {
    const { service, httpMock } = setup();
    service.refresh();
    httpMock.expectOne((r) => r.url === API_PATHS.riskStatus).flush('error', { status: 500, statusText: 'Server Error' });
    httpMock.expectOne((r) => r.url === API_PATHS.brokerWallet).flush(buildWallet());
    httpMock.expectOne((r) => r.url === API_PATHS.brokerOpenPositions).flush([]);
    httpMock.expectOne((r) => r.url === API_PATHS.riskLimits).flush(buildRawRiskLimits());
    httpMock.expectOne((r) => r.url === API_PATHS.riskHistory).flush({ count: 0, history: [] });

    expect(service.status()).toBeNull();
    expect(service.wallet()).not.toBeNull();
    expect(service.error()).not.toBeNull();
  });

  it('handles the {"limits": null} response without throwing', () => {
    const { service, httpMock } = setup();
    service.refresh();
    httpMock.expectOne((r) => r.url === API_PATHS.riskStatus).flush(buildRawRiskStatus());
    httpMock.expectOne((r) => r.url === API_PATHS.brokerWallet).flush(buildWallet());
    httpMock.expectOne((r) => r.url === API_PATHS.brokerOpenPositions).flush([]);
    httpMock.expectOne((r) => r.url === API_PATHS.riskLimits).flush({ limits: null });
    httpMock.expectOne((r) => r.url === API_PATHS.riskHistory).flush({ count: 0, history: [] });

    expect(service.limits()).toBeNull();
  });

  it('exposure/marginUtilization/riskLevel are derived from the polled data', () => {
    const { service, httpMock } = setup();
    service.refresh();
    httpMock.expectOne((r) => r.url === API_PATHS.riskStatus).flush(buildRawRiskStatus());
    httpMock.expectOne((r) => r.url === API_PATHS.brokerWallet).flush(buildWallet({ blocked_margin: 10000, net_worth: 100000 }));
    httpMock.expectOne((r) => r.url === API_PATHS.brokerOpenPositions).flush([buildBrokerPosition({ current_price: 100, quantity: 10 })]);
    httpMock.expectOne((r) => r.url === API_PATHS.riskLimits).flush(buildRawRiskLimits());
    httpMock.expectOne((r) => r.url === API_PATHS.riskHistory).flush({
      count: 1,
      history: [
        {
          allowed: true, rule: null, reason: null, timestamp: '2026-07-25T10:00:00Z', status: 'APPROVED',
          rule_results: [], risk_score: 80, remaining_daily_loss: null, remaining_daily_trades: null,
          remaining_margin: null, portfolio_exposure_percent: null,
        } satisfies RawRiskDecision,
      ],
    });

    expect(service.exposure().totalNotional).toBe(1000);
    expect(service.marginUtilization()?.usedMarginPercent).toBe(10);
    expect(service.riskLevel()).toBe('LOW');
  });

  it('auto-poll re-fetches on the configured interval, and ngOnDestroy stops it', fakeAsync(() => {
    const { service, httpMock } = setup();
    service.pollIntervalMs.set(5000);
    TestBed.flushEffects();

    tick(5000);
    flushRefresh(httpMock);

    tick(5000);
    flushRefresh(httpMock);

    service.ngOnDestroy();
    tick(10000);
    expect(() => httpMock.verify()).not.toThrow();
  }));

  it('ensureViolationsLoaded() fetches violations only once', () => {
    const { service, httpMock } = setup();
    service.ensureViolationsLoaded();
    httpMock.expectOne((r) => r.url === API_PATHS.riskViolations).flush([]);
    expect(service.violations()).toEqual([]);

    service.ensureViolationsLoaded();
    httpMock.expectNone((r) => r.url === API_PATHS.riskViolations);
  });

  it('ensureAuditEntriesLoaded() fetches audit entries only once', () => {
    const { service, httpMock } = setup();
    service.ensureAuditEntriesLoaded();
    httpMock.expectOne((r) => r.url === API_PATHS.auditLogs).flush([]);
    expect(service.auditEntries()).toEqual([]);

    service.ensureAuditEntriesLoaded();
    httpMock.expectNone((r) => r.url === API_PATHS.auditLogs);
  });

  it('ensureConfigLoaded() re-fetches every time it is called, unlike the other lazy resources', () => {
    const { service, httpMock } = setup();
    service.ensureConfigLoaded();
    httpMock.expectOne((r) => r.url === API_PATHS.riskConfig).flush(buildRawRiskConfig({ max_open_positions: 5 }));
    expect(service.editableConfig()?.maxOpenPositions).toBe(5);

    service.ensureConfigLoaded();
    httpMock.expectOne((r) => r.url === API_PATHS.riskConfig).flush(buildRawRiskConfig({ max_open_positions: 9 }));
    expect(service.editableConfig()?.maxOpenPositions).toBe(9);
  });

  it('submitConfigUpdate() posts only the diffed fields and triggers an out-of-band refresh on success', () => {
    const { service, httpMock } = setup();
    let result: unknown;
    service.submitConfigUpdate({ maxOpenPositions: 9 }).subscribe((config) => (result = config));

    const req = httpMock.expectOne((r) => r.url === API_PATHS.riskConfig && r.method === 'POST');
    expect(req.request.body).toEqual({ max_open_positions: 9 });
    req.flush(buildRawRiskConfig({ max_open_positions: 9 }));

    expect((result as { maxOpenPositions: number }).maxOpenPositions).toBe(9);

    // out-of-band refresh() fires
    flushRefresh(httpMock);
  });
});
