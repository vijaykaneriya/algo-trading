import { ChangeDetectionStrategy, Component, input, output } from '@angular/core';

import { EmptyStateComponent } from '@shared/components/empty-state/empty-state.component';
import { SkeletonLoaderComponent } from '@shared/components/skeleton-loader/skeleton-loader.component';
import { ButtonComponent } from '@shared/components/button/button.component';
import { RelativeTimePipe } from '@shared/pipes/relative-time.pipe';
import { StrategyStatusBadgeComponent } from '@features/strategy/components/strategy-status-badge/strategy-status-badge.component';
import type { Strategy } from '@features/strategy/models/strategy.model';

/**
 * Center panel — the main strategy list. Deliberately does NOT show
 * "Recent Signal Count" / "Success Rate" / "Last Execution" columns the
 * spec's Strategy List section also asks for: those come from
 * GET /strategies/{name}/statistics, a per-strategy call this bulk list
 * endpoint doesn't make (no N+1 fan-out here) — they're shown in
 * PerformanceSummaryComponent once a strategy is selected instead.
 */
@Component({
  selector: 'app-strategy-table',
  standalone: true,
  imports: [EmptyStateComponent, SkeletonLoaderComponent, ButtonComponent, RelativeTimePipe, StrategyStatusBadgeComponent],
  templateUrl: './strategy-table.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class StrategyTableComponent {
  readonly strategies = input<Strategy[]>([]);
  readonly favoriteNames = input<ReadonlySet<string>>(new Set());
  readonly selectedName = input<string | null>(null);
  readonly loading = input(false);
  readonly pendingActions = input<ReadonlySet<string>>(new Set());

  readonly rowSelected = output<string>();
  readonly favoriteToggled = output<string>();
  readonly enableClicked = output<string>();
  readonly disableClicked = output<string>();
  readonly pauseClicked = output<string>();
  readonly resumeClicked = output<string>();

  protected trackByName(_index: number, strategy: Strategy): string {
    return strategy.name;
  }

  protected isPending(name: string, action: string): boolean {
    return this.pendingActions().has(`${name}:${action}`);
  }
}
