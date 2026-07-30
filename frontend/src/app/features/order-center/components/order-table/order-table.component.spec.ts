import { TestBed } from '@angular/core/testing';

import { OrderTableComponent } from '@features/order-center/components/order-table/order-table.component';
import { buildOrder } from '@features/order-center/testing/order-center.testing';
import type { Order } from '@features/order-center/models/order.model';

const ORDERS: Order[] = [
  buildOrder({ id: '1', symbol: 'A', placedAt: new Date('2026-07-25T10:00:00Z') }),
  buildOrder({ id: '2', symbol: 'B', placedAt: new Date('2026-07-25T10:05:00Z') }),
  buildOrder({ id: '3', symbol: 'C', placedAt: new Date('2026-07-25T10:02:00Z') }),
];

function setup(orders: Order[] = ORDERS) {
  TestBed.configureTestingModule({ imports: [OrderTableComponent] });
  const fixture = TestBed.createComponent(OrderTableComponent);
  fixture.componentRef.setInput('orders', orders);
  fixture.detectChanges();
  return fixture;
}

function symbolCells(fixture: ReturnType<typeof setup>): string[] {
  return Array.from(fixture.nativeElement.querySelectorAll('tbody tr td:nth-child(3)') as NodeListOf<HTMLElement>).map((td) =>
    td.textContent?.trim(),
  ) as string[];
}

describe('OrderTableComponent', () => {
  it('sorts by placed date descending by default (most recent first)', () => {
    const fixture = setup();
    expect(symbolCells(fixture)).toEqual(['B', 'C', 'A']);
  });

  it('clicking a new sort column defaults to descending, clicking it again reverses to ascending', () => {
    const fixture = setup();
    const symbolHeader: HTMLElement = fixture.nativeElement.querySelectorAll('th')[2];
    symbolHeader.click();
    fixture.detectChanges();
    expect(symbolCells(fixture)).toEqual(['C', 'B', 'A']);

    symbolHeader.click();
    fixture.detectChanges();
    expect(symbolCells(fixture)).toEqual(['A', 'B', 'C']);
  });

  it('emits rowSelected with the order id when a row is clicked', () => {
    const fixture = setup();
    let selected: string | undefined;
    fixture.componentInstance.rowSelected.subscribe((id: string) => (selected = id));
    fixture.nativeElement.querySelector('tbody tr').click();
    expect(selected).toBe('2'); // most-recent-first, so row 0 is order id '2'
  });

  it('paginates client-side: only pageSize rows render per page', () => {
    const many = Array.from({ length: 25 }, (_, i) => buildOrder({ id: `${i}`, symbol: `S${i}` }));
    const fixture = setup(many);
    expect(fixture.nativeElement.querySelectorAll('tbody tr').length).toBe(20);
  });

  it('shows a skeleton while loading', () => {
    TestBed.configureTestingModule({ imports: [OrderTableComponent] });
    const fixture = TestBed.createComponent(OrderTableComponent);
    fixture.componentRef.setInput('loading', true);
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('app-skeleton-loader')).toBeTruthy();
    expect(fixture.nativeElement.querySelector('table')).toBeFalsy();
  });

  it('shows an error state with a working retry when failed', () => {
    TestBed.configureTestingModule({ imports: [OrderTableComponent] });
    const fixture = TestBed.createComponent(OrderTableComponent);
    fixture.componentRef.setInput('failed', true);
    fixture.detectChanges();
    let retried = false;
    fixture.componentInstance.retry.subscribe(() => (retried = true));
    fixture.nativeElement.querySelector('button')?.click();
    expect(retried).toBe(true);
  });

  it('shows an empty state when there are no orders', () => {
    const fixture = setup([]);
    expect(fixture.nativeElement.querySelector('app-empty-state')).toBeTruthy();
  });

  it('marks the Order Type column as honest-unavailable, not fabricated', () => {
    const fixture = setup();
    const orderTypeCell = fixture.nativeElement.querySelectorAll('tbody tr')[0].querySelectorAll('td')[7];
    expect(orderTypeCell.textContent.trim()).toBe('—');
    expect(orderTypeCell.getAttribute('title')).toContain('Not available');
  });
});
