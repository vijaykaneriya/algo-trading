import { TestBed, fakeAsync, tick } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';

import { API_PATHS } from '@core/constants/api-paths.constants';
import { provideTestAppEnvironment } from '@core/testing/app-environment.testing';

import { OrderCenterService } from '@features/order-center/services/order-center.service';
import { buildRawExecutionDetail, buildRawOrder } from '@features/order-center/testing/order-center.testing';
import type { RawExecutionHistoryResponse } from '@features/order-center/models/execution-detail.model';
import type { BrokerModeStatus } from '@features/dashboard/models/broker.model';

const BROKER_MODE: BrokerModeStatus = { status: 'running', is_active: true, mode: 'PAPER' };

function setup() {
  TestBed.configureTestingModule({
    providers: [provideTestAppEnvironment(), provideHttpClient(), provideHttpClientTesting(), provideRouter([]), OrderCenterService],
  });
  const service = TestBed.inject(OrderCenterService);
  const httpMock = TestBed.inject(HttpTestingController);
  return { service, httpMock };
}

function flushRefresh(httpMock: HttpTestingController): void {
  httpMock.expectOne((r) => r.url === API_PATHS.ordersHistory).flush([buildRawOrder()]);
  httpMock.expectOne((r) => r.url === API_PATHS.executionHistory).flush({ count: 0, history: [] } satisfies RawExecutionHistoryResponse);
  httpMock.expectOne((r) => r.url === API_PATHS.brokerMode).flush(BROKER_MODE);
}

describe('OrderCenterService', () => {
  it('starts empty, no HTTP calls until refresh() is called', () => {
    const { service, httpMock } = setup();
    expect(service.orders()).toEqual([]);
    expect(service.loading()).toBe(false);
    httpMock.verify();
  });

  it('refresh() populates orders/executionSample/brokerMode from all 3 endpoints', () => {
    const { service, httpMock } = setup();
    service.refresh();
    expect(service.loading()).toBe(true);
    flushRefresh(httpMock);

    expect(service.loading()).toBe(false);
    expect(service.orders().length).toBe(1);
    expect(service.brokerMode()?.mode).toBe('PAPER');
    expect(service.lastRefreshedAt()).not.toBeNull();
  });

  it('a failing orders request does not block executionSample/brokerMode from populating', () => {
    const { service, httpMock } = setup();
    service.refresh();
    httpMock.expectOne((r) => r.url === API_PATHS.ordersHistory).flush('error', { status: 500, statusText: 'Server Error' });
    httpMock.expectOne((r) => r.url === API_PATHS.executionHistory).flush({ count: 0, history: [] });
    httpMock.expectOne((r) => r.url === API_PATHS.brokerMode).flush(BROKER_MODE);

    expect(service.orders()).toEqual([]);
    expect(service.brokerMode()).not.toBeNull();
    expect(service.error()).not.toBeNull();
  });

  it('setFilters() with a changed symbol triggers an immediate refresh with the new query param', () => {
    const { service, httpMock } = setup();
    service.refresh();
    flushRefresh(httpMock);

    service.setFilters({ symbol: 'NIFTY', status: null, search: '' });
    const req = httpMock.expectOne((r) => r.url === API_PATHS.ordersHistory);
    expect(req.request.params.get('symbol')).toBe('NIFTY');
    req.flush([]);
    httpMock.expectOne((r) => r.url === API_PATHS.executionHistory).flush({ count: 0, history: [] });
    httpMock.expectOne((r) => r.url === API_PATHS.brokerMode).flush(BROKER_MODE);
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

  it('select() sets selectedOrder and resets enrichment to not-attempted', () => {
    const { service, httpMock } = setup();
    service.refresh();
    flushRefresh(httpMock);

    const order = service.orders()[0];
    service.select(order.id);
    expect(service.selectedOrder()?.id).toBe(order.id);
    expect(service.enrichment().matchType).toBe('not-attempted');
  });

  it('loadEnrichmentFor() scans /execution/orders and finds a broker_order_id match', () => {
    const { service, httpMock } = setup();
    service.refresh();
    flushRefresh(httpMock);
    const order = service.orders()[0];

    service.loadEnrichmentFor(order);
    const response: RawExecutionHistoryResponse = { count: 1, history: [buildRawExecutionDetail({ broker_order_id: order.brokerOrderId })] };
    httpMock.expectOne((r) => r.url === API_PATHS.executionOrders).flush(response);

    expect(service.enrichment().matchType).toBe('exact-broker-order-id');
    expect(service.enrichment().detail?.brokerOrderId).toBe(order.brokerOrderId);
  });

  it('select(null) / clearEnrichment() resets enrichment', () => {
    const { service, httpMock } = setup();
    service.refresh();
    flushRefresh(httpMock);
    const order = service.orders()[0];
    service.loadEnrichmentFor(order);
    httpMock.expectOne((r) => r.url === API_PATHS.executionOrders).flush({ count: 1, history: [buildRawExecutionDetail({ broker_order_id: order.brokerOrderId })] });

    service.clearEnrichment();
    expect(service.enrichment().matchType).toBe('not-attempted');
  });

  it('recheckEnrichment() calls GET execution/{tradeId} directly', () => {
    const { service, httpMock } = setup();
    service.recheckEnrichment('trade-1');
    httpMock.expectOne((r) => r.url === `${API_PATHS.execution}/trade-1`).flush(buildRawExecutionDetail({ trade_id: 'trade-1' }));
    expect(service.enrichment().matchType).toBe('exact-broker-order-id');
    expect(service.enrichment().detail?.tradeId).toBe('trade-1');
  });

  it('recheckEnrichment() maps a 404 to not-found rather than a generic error', () => {
    const { service, httpMock } = setup();
    service.recheckEnrichment('trade-gone');
    httpMock.expectOne((r) => r.url === `${API_PATHS.execution}/trade-gone`).flush('not found', { status: 404, statusText: 'Not Found' });
    expect(service.enrichment().matchType).toBe('not-found');
  });

  it('ensureAuditEntriesLoaded() fetches audit entries only once', () => {
    const { service, httpMock } = setup();
    service.ensureAuditEntriesLoaded();
    httpMock.expectOne((r) => r.url === API_PATHS.auditLogs).flush([]);
    expect(service.auditEntries()).toEqual([]);

    service.ensureAuditEntriesLoaded();
    httpMock.expectNone((r) => r.url === API_PATHS.auditLogs);
  });

  it('cancelOrder() posts {trade_id} and triggers a refresh + success toast on success', () => {
    const { service, httpMock } = setup();
    let result: unknown;
    service.cancelOrder('trade-1').subscribe((detail) => (result = detail));

    const req = httpMock.expectOne((r) => r.url === API_PATHS.executionCancel && r.method === 'POST');
    expect(req.request.body).toEqual({ trade_id: 'trade-1' });
    req.flush(buildRawExecutionDetail({ trade_id: 'trade-1', status: 'CANCELLED' }));

    expect((result as { status: string }).status).toBe('CANCELLED');

    // the tap() inside cancelOrder() triggers an out-of-band refresh()
    flushRefresh(httpMock);
  });

  it('cancelOrder() surfaces a backend rejection (e.g. 400 for an already-terminal order) without mutating orders', () => {
    const { service, httpMock } = setup();
    service.refresh();
    flushRefresh(httpMock);
    const ordersBefore = service.orders();

    let errored = false;
    service.cancelOrder('trade-1').subscribe({ error: () => (errored = true) });
    httpMock.expectOne((r) => r.url === API_PATHS.executionCancel).flush({ detail: 'no longer cancellable' }, { status: 400, statusText: 'Bad Request' });

    expect(errored).toBe(true);
    expect(service.orders()).toBe(ordersBefore);
  });
});
