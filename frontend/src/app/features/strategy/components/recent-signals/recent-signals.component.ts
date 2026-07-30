import { ChangeDetectionStrategy, Component, input } from '@angular/core';

import { CardComponent } from '@shared/components/card/card.component';
import { EmptyStateComponent } from '@shared/components/empty-state/empty-state.component';
import { SkeletonLoaderComponent } from '@shared/components/skeleton-loader/skeleton-loader.component';
import { RelativeTimePipe } from '@shared/pipes/relative-time.pipe';
import { PercentageFormatPipe } from '@shared/pipes/percentage-format.pipe';
import type { StrategySignal } from '@features/strategy/models/strategy.model';

/**
 * `confidence`/`decisionStatus`/`executionStatus`/`currentState` render
 * as "—" when `null` — they're always null today (see strategy.model.ts)
 * since the Decision Engine doesn't persist those outcomes per-signal
 * yet. Supports live updates by simply re-rendering whenever `signals`
 * changes — the parent (StrategyService) is what patches that input in
 * response to realtime events; this component has no subscription of
 * its own.
 */
@Component({
  selector: 'app-recent-signals',
  standalone: true,
  imports: [CardComponent, EmptyStateComponent, SkeletonLoaderComponent, RelativeTimePipe, PercentageFormatPipe],
  templateUrl: './recent-signals.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class RecentSignalsComponent {
  readonly signals = input<StrategySignal[]>([]);
  readonly loading = input(false);
  readonly title = input('Recent Signals');

  protected trackById(_index: number, signal: StrategySignal): string {
    return signal.id;
  }
}
