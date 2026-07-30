import { TestBed } from '@angular/core/testing';
import { RecentTradesComponent } from '@features/dashboard/components/recent-trades/recent-trades.component';
import type { TradeHistoryEntry } from '@features/dashboard/models/history.model';

function setup() {
  TestBed.configureTestingModule({ imports: [RecentTradesComponent] });
  const fixture = TestBed.createComponent(RecentTradesComponent);
  fixture.detectChanges();
  return fixture;
}

const TRADE: TradeHistoryEntry = {
  id: '1',
  trade_id: 't-1',
  symbol: 'NIFTY24DEC24000CE',
  strategy_name: 'EMA_9_21_RSI_VWAP',
  quantity: 75,
  entry_price: 120,
  exit_price: 150,
  entry_time: new Date().toISOString(),
  exit_time: new Date().toISOString(),
  exit_reason: 'TARGET_HIT',
  net_pnl: 2250,
};

describe('RecentTradesComponent', () => {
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
    expect(fixture.nativeElement.querySelector('app-error-state')).toBeTruthy();

    let retried = false;
    fixture.componentInstance.retry.subscribe(() => (retried = true));
    (fixture.nativeElement.querySelector('button') as HTMLButtonElement).click();
    expect(retried).toBe(true);
  });

  it('shows an empty state when there are no trades', () => {
    const fixture = setup();
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('app-empty-state')).toBeTruthy();
  });

  it('renders a table row per trade, with net P&L tone by sign', () => {
    const fixture = setup();
    fixture.componentRef.setInput('trades', [TRADE, { ...TRADE, id: '2', net_pnl: -500 }]);
    fixture.detectChanges();

    const rows = fixture.nativeElement.querySelectorAll('tbody tr');
    expect(rows.length).toBe(2);
    expect(rows[0].textContent).toContain('NIFTY24DEC24000CE');
    expect(rows[0].querySelector('.text-success')).toBeTruthy();
    expect(rows[1].querySelector('.text-danger')).toBeTruthy();
  });
});
