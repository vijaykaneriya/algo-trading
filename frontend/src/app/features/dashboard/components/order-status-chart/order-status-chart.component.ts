import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';
import type { EChartsOption } from 'echarts';

import { CardComponent } from '@shared/components/card/card.component';
import { EmptyStateComponent } from '@shared/components/empty-state/empty-state.component';
import { EChartComponent } from '@features/dashboard/components/echart/echart.component';

/** "Order Status Summary" — pending/rejected/completed counts, derived from DashboardService's own order-status buckets (see that service's docstring for exactly which OrderStatus values fall in each bucket). */
@Component({
  selector: 'app-order-status-chart',
  standalone: true,
  imports: [CardComponent, EmptyStateComponent, EChartComponent],
  templateUrl: './order-status-chart.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class OrderStatusChartComponent {
  readonly pendingCount = input(0);
  readonly rejectedCount = input(0);
  readonly completedCount = input(0);

  protected readonly total = computed(() => this.pendingCount() + this.rejectedCount() + this.completedCount());

  protected readonly chartOption = computed<EChartsOption>(() => ({
    tooltip: { trigger: 'item' },
    legend: { bottom: 0 },
    series: [
      {
        type: 'pie',
        radius: ['45%', '70%'],
        avoidLabelOverlap: true,
        label: { formatter: '{b}: {c}' },
        data: [
          { value: this.completedCount(), name: 'Completed', itemStyle: { color: '#22c55e' } },
          { value: this.pendingCount(), name: 'Pending', itemStyle: { color: '#f59e0b' } },
          { value: this.rejectedCount(), name: 'Rejected', itemStyle: { color: '#ef4444' } },
        ],
      },
    ],
  }));
}
