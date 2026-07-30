import { TestBed } from '@angular/core/testing';
import { RecentOrdersComponent } from '@features/dashboard/components/recent-orders/recent-orders.component';
import type { OrderHistoryEntry } from '@features/dashboard/models/history.model';

function setup() {
  TestBed.configureTestingModule({ imports: [RecentOrdersComponent] });
  const fixture = TestBed.createComponent(RecentOrdersComponent);
  fixture.detectChanges();
  return fixture;
}

const ORDER: OrderHistoryEntry = {
  id: '1',
  broker_order_id: 'b-1',
  symbol: 'NIFTY24DEC24000CE',
  side: 'BUY',
  status: 'FILLED',
  quantity: 75,
  filled_price: 120,
  placed_at: new Date().toISOString(),
};

describe('RecentOrdersComponent', () => {
  it('shows a skeleton while loading', () => {
    const fixture = setup();
    fixture.componentRef.setInput('loading', true);
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('app-skeleton-loader')).toBeTruthy();
  });

  it('shows an error state with a retry button when failed', () => {
    const fixture = setup();
    fixture.componentRef.setInput('failed', true);
    fixture.detectChanges();
    let retried = false;
    fixture.componentInstance.retry.subscribe(() => (retried = true));
    (fixture.nativeElement.querySelector('button') as HTMLButtonElement).click();
    expect(retried).toBe(true);
  });

  it('shows an empty state when there are no orders', () => {
    const fixture = setup();
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('app-empty-state')).toBeTruthy();
  });

  it('renders a row per order with a status badge, and "—" for an unfilled price', () => {
    const fixture = setup();
    fixture.componentRef.setInput('orders', [ORDER, { ...ORDER, id: '2', status: 'REJECTED', filled_price: null }]);
    fixture.detectChanges();

    const rows = fixture.nativeElement.querySelectorAll('tbody tr');
    expect(rows.length).toBe(2);
    expect(rows[0].querySelector('.badge').className).toContain('text-bg-success');
    expect(rows[1].querySelector('.badge').className).toContain('text-bg-danger');
    expect(rows[1].textContent).toContain('—');
  });
});
