import { TestBed } from '@angular/core/testing';

import { OrderDetailDialogComponent } from '@features/order-center/components/order-detail-dialog/order-detail-dialog.component';
import { buildExecutionDetail, buildOrder } from '@features/order-center/testing/order-center.testing';
import type { OrderEnrichment } from '@features/order-center/models/order-enrichment.model';

function setup(orderOverrides: Parameters<typeof buildOrder>[0] = {}, enrichment: OrderEnrichment = { matchType: 'not-attempted', detail: null }) {
  TestBed.configureTestingModule({ imports: [OrderDetailDialogComponent] });
  const fixture = TestBed.createComponent(OrderDetailDialogComponent);
  fixture.componentRef.setInput('order', buildOrder(orderOverrides));
  fixture.componentRef.setInput('enrichment', enrichment);
  fixture.detectChanges();
  return fixture;
}

describe('OrderDetailDialogComponent', () => {
  it('does not render when order is null', () => {
    TestBed.configureTestingModule({ imports: [OrderDetailDialogComponent] });
    const fixture = TestBed.createComponent(OrderDetailDialogComponent);
    fixture.componentRef.setInput('enrichment', { matchType: 'not-attempted', detail: null });
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('.modal')).toBeFalsy();
  });

  it('does not show a Cancel button when the order status is terminal', () => {
    const fixture = setup({ status: 'FILLED' }, { matchType: 'exact-broker-order-id', detail: buildExecutionDetail({ tradeId: 'trade-1' }) });
    const text = fixture.nativeElement.textContent as string;
    expect(text).toContain('Cancel not available');
    expect(fixture.nativeElement.querySelector('.btn-outline-danger')).toBeFalsy();
  });

  it('does not show a Cancel button when the order is cancellable but no trade_id has resolved yet', () => {
    const fixture = setup({ status: 'PENDING' }, { matchType: 'not-found', detail: null });
    expect(fixture.nativeElement.querySelector('.btn-outline-danger')).toBeFalsy();
  });

  it('does not show a Cancel button even for a matched execution with a null trade_id', () => {
    const fixture = setup({ status: 'PENDING' }, { matchType: 'exact-broker-order-id', detail: buildExecutionDetail({ tradeId: null }) });
    expect(fixture.nativeElement.querySelector('.btn-outline-danger')).toBeFalsy();
  });

  it('shows the Cancel button when the order is cancellable and a trade_id has resolved', () => {
    const fixture = setup({ status: 'PENDING' }, { matchType: 'exact-broker-order-id', detail: buildExecutionDetail({ tradeId: 'trade-1' }) });
    expect(fixture.nativeElement.querySelector('.btn-outline-danger')).toBeTruthy();
  });

  it('clicking Cancel Order does NOT emit cancelConfirmed — it only opens the confirm dialog', () => {
    const fixture = setup({ status: 'PENDING' }, { matchType: 'exact-broker-order-id', detail: buildExecutionDetail({ tradeId: 'trade-1' }) });
    let emitted: unknown;
    fixture.componentInstance.cancelConfirmed.subscribe((tradeId: string) => (emitted = tradeId));

    (fixture.nativeElement.querySelector('.btn-outline-danger') as HTMLButtonElement).click();
    fixture.detectChanges();

    expect(emitted).toBeUndefined();
    expect(fixture.nativeElement.querySelectorAll('.modal').length).toBe(2); // detail modal + confirm modal
  });

  it('confirming the dialog emits cancelConfirmed with the resolved trade_id', () => {
    const fixture = setup({ status: 'PENDING' }, { matchType: 'exact-broker-order-id', detail: buildExecutionDetail({ tradeId: 'trade-1' }) });
    let emitted: string | undefined;
    fixture.componentInstance.cancelConfirmed.subscribe((tradeId: string) => (emitted = tradeId));

    (fixture.nativeElement.querySelector('.btn-outline-danger') as HTMLButtonElement).click();
    fixture.componentInstance['onCancelConfirmed']();
    fixture.detectChanges();

    expect(emitted).toBe('trade-1');
  });

  it('cancelling the confirm dialog does not emit cancelConfirmed', () => {
    const fixture = setup({ status: 'PENDING' }, { matchType: 'exact-broker-order-id', detail: buildExecutionDetail({ tradeId: 'trade-1' }) });
    let emitted: unknown;
    fixture.componentInstance.cancelConfirmed.subscribe((tradeId: string) => (emitted = tradeId));

    (fixture.nativeElement.querySelector('.btn-outline-danger') as HTMLButtonElement).click();
    fixture.componentInstance['onCancelCancelled']();
    fixture.detectChanges();

    expect(emitted).toBeUndefined();
  });

  it('switching tabs emits tabActivated', () => {
    const fixture = setup();
    let activated: string | undefined;
    fixture.componentInstance.tabActivated.subscribe((tab: string) => (activated = tab));

    const auditButton = Array.from(fixture.nativeElement.querySelectorAll('.nav-link') as NodeListOf<HTMLButtonElement>).find((b) =>
      b.textContent?.includes('Audit'),
    )!;
    auditButton.click();

    expect(activated).toBe('audit');
  });
});
