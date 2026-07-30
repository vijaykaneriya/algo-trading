import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';
import type { EChartsOption } from 'echarts';

import { CardComponent } from '@shared/components/card/card.component';
import { EmptyStateComponent } from '@shared/components/empty-state/empty-state.component';
import { EChartComponent } from '@features/dashboard/components/echart/echart.component';

/** "Trade Distribution" — winning vs. losing trade counts, straight from `GET broker/pnl`'s own `winning_trades`/`losing_trades` fields. */
@Component({
  selector: 'app-trade-distribution-chart',
  standalone: true,
  imports: [CardComponent, EmptyStateComponent, EChartComponent],
  templateUrl: './trade-distribution-chart.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class TradeDistributionChartComponent {
  readonly winningTrades = input(0);
  readonly losingTrades = input(0);

  protected readonly total = computed(() => this.winningTrades() + this.losingTrades());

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
          { value: this.winningTrades(), name: 'Winning', itemStyle: { color: '#22c55e' } },
          { value: this.losingTrades(), name: 'Losing', itemStyle: { color: '#ef4444' } },
        ],
      },
    ],
  }));
}
