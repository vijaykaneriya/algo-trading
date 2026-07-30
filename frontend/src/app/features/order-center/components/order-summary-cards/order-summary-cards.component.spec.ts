import type { ComponentFixture } from '@angular/core/testing';
import { TestBed } from '@angular/core/testing';

import { OrderSummaryCardsComponent } from '@features/order-center/components/order-summary-cards/order-summary-cards.component';
import { buildOrder } from '@features/order-center/testing/order-center.testing';

describe('OrderSummaryCardsComponent', () => {
  let fixture: ComponentFixture<OrderSummaryCardsComponent>;

  beforeEach(() => {
    TestBed.configureTestingModule({ imports: [OrderSummaryCardsComponent] });
    fixture = TestBed.createComponent(OrderSummaryCardsComponent);
    fixture.componentRef.setInput('orders', [
      buildOrder({ status: 'PENDING' }),
      buildOrder({ status: 'ACCEPTED' }),
      buildOrder({ status: 'OPEN' }),
      buildOrder({ status: 'FILLED' }),
      buildOrder({ status: 'REJECTED' }),
    ]);
    fixture.componentRef.setInput('avgExecutionTimeSeconds', 12.5);
    fixture.componentRef.setInput('avgFillTimeSeconds', null);
    fixture.componentRef.setInput('brokerMode', { status: 'running', is_active: true, mode: 'PAPER' });
    fixture.componentRef.setInput('lastRefreshedAt', new Date());
    fixture.detectChanges();
  });

  it('renders all 12 numeric-style cards plus Broker Connectivity and Last Updated', () => {
    const cards = fixture.nativeElement.querySelectorAll('app-order-summary-card');
    expect(cards.length).toBe(12);
    expect(fixture.nativeElement.textContent).toContain('Broker Connectivity');
    expect(fixture.nativeElement.textContent).toContain('Last Updated');
  });

  it('Queued and Expired always render as unavailable, never a fabricated 0', () => {
    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text.split('Not available').length - 1).toBe(2);
  });

  it('combines ACCEPTED and OPEN into the Accepted card count', () => {
    const cards = Array.from(fixture.nativeElement.querySelectorAll('app-order-summary-card') as NodeListOf<HTMLElement>);
    const acceptedCard = cards.find((c) => c.textContent?.includes('Accepted'));
    expect(acceptedCard?.textContent).toContain('2');
  });
});
