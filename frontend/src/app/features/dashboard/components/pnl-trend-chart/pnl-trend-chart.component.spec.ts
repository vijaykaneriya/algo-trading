import { TestBed } from '@angular/core/testing';
import { PnlTrendChartComponent } from '@features/dashboard/components/pnl-trend-chart/pnl-trend-chart.component';
import type { TradeHistoryEntry } from '@features/dashboard/models/history.model';
import { provideTestAppEnvironment } from '@core/testing/app-environment.testing';

function setup() {
  TestBed.configureTestingModule({ imports: [PnlTrendChartComponent], providers: [provideTestAppEnvironment()] });
  const fixture = TestBed.createComponent(PnlTrendChartComponent);
  fixture.detectChanges();
  return fixture;
}

function trade(id: string, exitTime: string, netPnl: number): TradeHistoryEntry {
  return {
    id,
    trade_id: id,
    symbol: 'NIFTY',
    strategy_name: 's',
    quantity: 75,
    entry_price: 100,
    exit_price: 100,
    entry_time: exitTime,
    exit_time: exitTime,
    exit_reason: 'TARGET_HIT',
    net_pnl: netPnl,
  };
}

describe('PnlTrendChartComponent', () => {
  it('shows an empty state when there are no trades', () => {
    const fixture = setup();
    expect(fixture.nativeElement.querySelector('app-empty-state')).toBeTruthy();
    expect(fixture.nativeElement.querySelector('app-echart')).toBeFalsy();
  });

  it('renders the chart once trades exist', () => {
    const fixture = setup();
    fixture.componentRef.setInput('trades', [trade('1', '2026-01-01T10:00:00Z', 100)]);
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('app-echart')).toBeTruthy();
  });

  it('computes a cumulative P&L series sorted by exit time, not input order', () => {
    const fixture = setup();
    fixture.componentRef.setInput('trades', [
      trade('2', '2026-01-01T12:00:00Z', 200), // later, but listed first
      trade('1', '2026-01-01T10:00:00Z', 100), // earlier
    ]);
    fixture.detectChanges();

    const option = fixture.componentInstance['chartOption']();
    const series = option.series as { data: [string, number][] }[];
    const data = series[0].data;
    expect(data[0][1]).toBe(100); // earliest trade's cumulative value first
    expect(data[1][1]).toBe(300); // 100 + 200 cumulative
  });
});
