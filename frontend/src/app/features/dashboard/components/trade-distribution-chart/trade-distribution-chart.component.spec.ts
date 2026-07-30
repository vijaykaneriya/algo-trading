import { TestBed } from '@angular/core/testing';
import { TradeDistributionChartComponent } from '@features/dashboard/components/trade-distribution-chart/trade-distribution-chart.component';
import { provideTestAppEnvironment } from '@core/testing/app-environment.testing';

function setup() {
  TestBed.configureTestingModule({ imports: [TradeDistributionChartComponent], providers: [provideTestAppEnvironment()] });
  const fixture = TestBed.createComponent(TradeDistributionChartComponent);
  fixture.detectChanges();
  return fixture;
}

describe('TradeDistributionChartComponent', () => {
  it('shows an empty state when winning + losing trades total zero', () => {
    const fixture = setup();
    expect(fixture.nativeElement.querySelector('app-empty-state')).toBeTruthy();
  });

  it('renders the chart with winning/losing counts once there is at least one trade', () => {
    const fixture = setup();
    fixture.componentRef.setInput('winningTrades', 7);
    fixture.componentRef.setInput('losingTrades', 3);
    fixture.detectChanges();

    expect(fixture.nativeElement.querySelector('app-echart')).toBeTruthy();
    const option = fixture.componentInstance['chartOption']();
    const series = option.series as { data: { name: string; value: number; itemStyle: { color: string } }[] }[];
    expect(series[0].data).toEqual([
      { name: 'Winning', value: 7, itemStyle: { color: '#22c55e' } },
      { name: 'Losing', value: 3, itemStyle: { color: '#ef4444' } },
    ]);
  });
});
