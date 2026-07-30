import { ChangeDetectionStrategy, Component, input } from '@angular/core';

import { CardComponent } from '@shared/components/card/card.component';
import { SkeletonLoaderComponent } from '@shared/components/skeleton-loader/skeleton-loader.component';
import { RelativeTimePipe } from '@shared/pipes/relative-time.pipe';
import { PercentageFormatPipe } from '@shared/pipes/percentage-format.pipe';
import { CurrencyCompactPipe } from '@shared/pipes/currency-compact.pipe';
import type { StrategyStatistics } from '@features/strategy/models/strategy.model';

/**
 * Every number here comes straight from GET /strategies/{name}/statistics
 * — nothing is computed client-side. `approved`/`rejected` render as
 * "Not tracked" (not "0") when `null`, since the backend genuinely
 * doesn't have that data yet (Decision Engine results aren't persisted)
 * — see StrategyRegistryService's docstring for why.
 */
@Component({
  selector: 'app-performance-summary',
  standalone: true,
  imports: [CardComponent, SkeletonLoaderComponent, RelativeTimePipe, PercentageFormatPipe, CurrencyCompactPipe],
  templateUrl: './performance-summary.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class PerformanceSummaryComponent {
  readonly statistics = input<StrategyStatistics | null>(null);
  readonly loading = input(false);

  protected formatCount(value: number | null): string {
    return value === null ? 'Not tracked' : String(value);
  }

  protected formatSeconds(value: number | null): string {
    if (value === null) {
      return '—';
    }
    const minutes = Math.round(value / 60);
    return minutes < 60 ? `${minutes}m` : `${(minutes / 60).toFixed(1)}h`;
  }
}
