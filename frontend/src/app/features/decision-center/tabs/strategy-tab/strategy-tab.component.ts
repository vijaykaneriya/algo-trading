import { ChangeDetectionStrategy, Component, booleanAttribute, input } from '@angular/core';

import { SkeletonLoaderComponent } from '@shared/components/skeleton-loader/skeleton-loader.component';
import { StrategyStatusBadgeComponent } from '@features/strategy/components/strategy-status-badge/strategy-status-badge.component';
import type { Strategy } from '@features/strategy/models/strategy.model';

/**
 * Cross-links to `GET strategies/{name}` (existing, working endpoint,
 * reused via `DecisionService.ensureStrategySnapshotLoaded()`) —
 * presentational only, fetching is orchestrated by the page. Shows the
 * strategy's *current* status/health/config, not a snapshot of its state
 * at the moment this decision was made (no such snapshot exists).
 */
@Component({
  selector: 'app-strategy-tab',
  standalone: true,
  imports: [SkeletonLoaderComponent, StrategyStatusBadgeComponent],
  templateUrl: './strategy-tab.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class StrategyTabComponent {
  readonly strategyName = input.required<string>();
  readonly strategy = input<Strategy | null>(null);
  readonly loading = input(false, { transform: booleanAttribute });
}
