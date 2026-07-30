import { TestBed } from '@angular/core/testing';
import { OrderStatusChartComponent } from '@features/dashboard/components/order-status-chart/order-status-chart.component';
import { provideTestAppEnvironment } from '@core/testing/app-environment.testing';

function setup() {
  TestBed.configureTestingModule({ imports: [OrderStatusChartComponent], providers: [provideTestAppEnvironment()] });
  const fixture = TestBed.createComponent(OrderStatusChartComponent);
  fixture.detectChanges();
  return fixture;
}

describe('OrderStatusChartComponent', () => {
  it('shows an empty state when pending + rejected + completed total zero', () => {
    const fixture = setup();
    expect(fixture.nativeElement.querySelector('app-empty-state')).toBeTruthy();
  });

  it('renders the chart with all three buckets once any order exists', () => {
    const fixture = setup();
    fixture.componentRef.setInput('pendingCount', 2);
    fixture.componentRef.setInput('rejectedCount', 1);
    fixture.componentRef.setInput('completedCount', 5);
    fixture.detectChanges();

    expect(fixture.nativeElement.querySelector('app-echart')).toBeTruthy();
    const option = fixture.componentInstance['chartOption']();
    const series = option.series as { data: { name: string; value: number }[] }[];
    const values = Object.fromEntries(series[0].data.map((d) => [d.name, d.value]));
    expect(values).toEqual({ Completed: 5, Pending: 2, Rejected: 1 });
  });
});
