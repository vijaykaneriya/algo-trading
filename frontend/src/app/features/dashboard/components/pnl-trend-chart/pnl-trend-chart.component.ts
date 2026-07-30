import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';
import type { EChartsOption } from 'echarts';

import { CardComponent } from '@shared/components/card/card.component';
import { EmptyStateComponent } from '@shared/components/empty-state/empty-state.component';
import { EChartComponent } from '@features/dashboard/components/echart/echart.component';
import type { TradeHistoryEntry } from '@features/dashboard/models/history.model';

/**
 * "Today's P&L Trend" — the backend has no intraday mark-to-market P&L
 * time series endpoint (`PnLResponse` is a point-in-time snapshot, not
 * a series), so this plots cumulative realized P&L across today's
 * *completed* trades in exit order instead of inventing data points
 * that don't exist. Real numbers, honestly reframed — not a continuous
 * P&L curve.
 */
@Component({
  selector: 'app-pnl-trend-chart',
  standalone: true,
  imports: [CardComponent, EmptyStateComponent, EChartComponent],
  templateUrl: './pnl-trend-chart.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class PnlTrendChartComponent {
  readonly trades = input<TradeHistoryEntry[]>([]);

  protected readonly chartOption = computed<EChartsOption>(() => {
    const sorted = [...this.trades()].sort(
      (a, b) => new Date(a.exit_time).getTime() - new Date(b.exit_time).getTime(),
    );
    let cumulative = 0;
    const data = sorted.map((trade): [string, number] => {
      cumulative += trade.net_pnl;
      return [trade.exit_time, Math.round(cumulative * 100) / 100];
    });

    return {
      grid: { left: 56, right: 16, top: 16, bottom: 32 },
      tooltip: { trigger: 'axis', valueFormatter: (value) => `₹${value}` },
      xAxis: { type: 'time' },
      yAxis: { type: 'value', axisLabel: { formatter: '₹{value}' } },
      series: [
        {
          type: 'line',
          name: 'Cumulative P&L',
          data,
          smooth: true,
          areaStyle: {},
          lineStyle: { width: 2 },
        },
      ],
    };
  });
}
