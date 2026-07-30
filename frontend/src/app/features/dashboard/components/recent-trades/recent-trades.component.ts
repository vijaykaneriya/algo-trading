import { ChangeDetectionStrategy, Component, booleanAttribute, input, output } from '@angular/core';

import { CardComponent } from '@shared/components/card/card.component';
import { EmptyStateComponent } from '@shared/components/empty-state/empty-state.component';
import { ErrorStateComponent } from '@shared/components/error-state/error-state.component';
import { SkeletonLoaderComponent } from '@shared/components/skeleton-loader/skeleton-loader.component';
import { CurrencyCompactPipe } from '@shared/pipes/currency-compact.pipe';
import { HumanizeEnumPipe } from '@shared/pipes/humanize-enum.pipe';
import { RelativeTimePipe } from '@shared/pipes/relative-time.pipe';
import type { TradeHistoryEntry } from '@features/dashboard/models/history.model';

/**
 * The last N DB-persisted trades (`GET trades/history`) — a fixed-size
 * recent-activity widget, not a sortable/paginated trade blotter (that
 * belongs to a future dedicated Trades page this dashboard doesn't
 * build; see the spec's own "operational dashboard, not analytics
 * page" framing).
 */
@Component({
  selector: 'app-recent-trades',
  standalone: true,
  imports: [CardComponent, EmptyStateComponent, ErrorStateComponent, SkeletonLoaderComponent, CurrencyCompactPipe, HumanizeEnumPipe, RelativeTimePipe],
  templateUrl: './recent-trades.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class RecentTradesComponent {
  readonly trades = input<TradeHistoryEntry[]>([]);
  readonly loading = input(false, { transform: booleanAttribute });
  readonly failed = input(false, { transform: booleanAttribute });

  readonly retry = output<void>();

  protected trackByTradeId(_index: number, trade: TradeHistoryEntry): string {
    return trade.id;
  }
}
