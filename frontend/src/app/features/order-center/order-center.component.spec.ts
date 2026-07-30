import { TestBed } from '@angular/core/testing';
import { By } from '@angular/platform-browser';
import { provideRouter } from '@angular/router';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';

import { API_PATHS } from '@core/constants/api-paths.constants';
import { provideTestAppEnvironment } from '@core/testing/app-environment.testing';

import { OrderCenterComponent } from '@features/order-center/order-center.component';
import { OrderTableComponent } from '@features/order-center/components/order-table/order-table.component';
import { OrderDetailDialogComponent } from '@features/order-center/components/order-detail-dialog/order-detail-dialog.component';
import { buildRawExecutionDetail, buildRawOrder } from '@features/order-center/testing/order-center.testing';
import type { RawExecutionDetail, RawExecutionHistoryResponse } from '@features/order-center/models/execution-detail.model';
import type { BrokerModeStatus } from '@features/dashboard/models/broker.model';

function setup() {
  TestBed.configureTestingModule({
    imports: [OrderCenterComponent],
    providers: [provideTestAppEnvironment(), provideHttpClient(), provideHttpClientTesting(), provideRouter([])],
  });
  const fixture = TestBed.createComponent(OrderCenterComponent);
  const httpMock = TestBed.inject(HttpTestingController);

  fixture.detectChanges(); // ngOnInit -> refresh()
  httpMock.expectOne((r) => r.url === API_PATHS.ordersHistory).flush([buildRawOrder()]);
  httpMock.expectOne((r) => r.url === API_PATHS.executionHistory).flush({ count: 0, history: [] } satisfies RawExecutionHistoryResponse);
  httpMock.expectOne((r) => r.url === API_PATHS.brokerMode).flush({ status: 'running', is_active: true, mode: 'PAPER' } satisfies BrokerModeStatus);
  fixture.detectChanges();

  return { fixture, httpMock };
}

describe('OrderCenterComponent', () => {
  it('loads orders and renders them in the table', () => {
    const { fixture } = setup();
    const table = fixture.debugElement.query(By.directive(OrderTableComponent)).componentInstance as OrderTableComponent;
    expect(table.orders().length).toBe(1);
  });

  it('renders the summary cards grid', () => {
    const { fixture } = setup();
    expect(fixture.nativeElement.querySelectorAll('app-order-summary-card').length).toBe(12);
  });

  it('selecting a row updates selectedOrderId and triggers enrichment lookup', () => {
    const { fixture, httpMock } = setup();
    const table = fixture.debugElement.query(By.directive(OrderTableComponent)).componentInstance as OrderTableComponent;
    const order = table.orders()[0];

    table.rowSelected.emit(order.id);
    fixture.detectChanges();

    httpMock.expectOne((r) => r.url === API_PATHS.executionOrders).flush({ count: 0, history: [] });
    fixture.detectChanges();

    expect(table.selectedOrderId()).toBe(order.id);
  });

  it('wires the dialog cancelConfirmed output to OrderCenterService.cancelOrder() and refreshes on success', () => {
    const { fixture, httpMock } = setup();
    const table = fixture.debugElement.query(By.directive(OrderTableComponent)).componentInstance as OrderTableComponent;
    const order = table.orders()[0];

    table.rowSelected.emit(order.id);
    fixture.detectChanges();
    httpMock
      .expectOne((r) => r.url === API_PATHS.executionOrders)
      .flush({ count: 1, history: [buildRawExecutionDetail({ broker_order_id: order.brokerOrderId, trade_id: 'trade-1' })] } satisfies RawExecutionHistoryResponse);
    fixture.detectChanges();

    const dialog = fixture.debugElement.query(By.directive(OrderDetailDialogComponent)).componentInstance as OrderDetailDialogComponent;
    dialog.cancelConfirmed.emit('trade-1');
    fixture.detectChanges();

    httpMock.expectOne((r) => r.url === API_PATHS.executionCancel).flush(buildRawExecutionDetail({ trade_id: 'trade-1' }) satisfies RawExecutionDetail);

    httpMock.expectOne((r) => r.url === API_PATHS.ordersHistory).flush([buildRawOrder()]);
    httpMock.expectOne((r) => r.url === API_PATHS.executionHistory).flush({ count: 0, history: [] } satisfies RawExecutionHistoryResponse);
    httpMock.expectOne((r) => r.url === API_PATHS.brokerMode).flush({ status: 'running', is_active: true, mode: 'PAPER' } satisfies BrokerModeStatus);
    fixture.detectChanges();

    httpMock.verify();
  });
});
