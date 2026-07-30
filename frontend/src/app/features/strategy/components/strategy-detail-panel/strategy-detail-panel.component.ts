import { ChangeDetectionStrategy, Component, input, output } from '@angular/core';

import { CardComponent } from '@shared/components/card/card.component';
import { EmptyStateComponent } from '@shared/components/empty-state/empty-state.component';
import { RelativeTimePipe } from '@shared/pipes/relative-time.pipe';
import { StrategyStatusBadgeComponent } from '@features/strategy/components/strategy-status-badge/strategy-status-badge.component';
import { StrategyQuickActionsComponent } from '@features/strategy/components/strategy-quick-actions/strategy-quick-actions.component';
import { StrategyConfigurationComponent } from '@features/strategy/components/strategy-configuration/strategy-configuration.component';
import { PerformanceSummaryComponent } from '@features/strategy/components/performance-summary/performance-summary.component';
import { RecentSignalsComponent } from '@features/strategy/components/recent-signals/recent-signals.component';
import type { Strategy, StrategyConfigPatch, StrategySignal, StrategyStatistics } from '@features/strategy/models/strategy.model';

/**
 * Right panel — composes everything the spec's "Strategy Details" /
 * "Strategy Configuration" / "Strategy Performance Summary" / "Recent
 * Strategy Signals" / "Quick Actions" sections ask for into one column.
 * "Dependencies" renders as "Not tracked" — no backend field exists for
 * inter-strategy dependencies (StrategyManager has no such concept
 * today); not fabricated.
 */
@Component({
  selector: 'app-strategy-detail-panel',
  standalone: true,
  imports: [
    CardComponent,
    EmptyStateComponent,
    RelativeTimePipe,
    StrategyStatusBadgeComponent,
    StrategyQuickActionsComponent,
    StrategyConfigurationComponent,
    PerformanceSummaryComponent,
    RecentSignalsComponent,
  ],
  templateUrl: './strategy-detail-panel.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class StrategyDetailPanelComponent {
  readonly strategy = input<Strategy | null>(null);
  readonly statistics = input<StrategyStatistics | null>(null);
  readonly statisticsLoading = input(false);
  readonly signals = input<StrategySignal[]>([]);
  readonly signalsLoading = input(false);
  readonly configSaving = input(false);
  readonly pendingActions = input<ReadonlySet<string>>(new Set());
  readonly refreshLoading = input(false);

  readonly enableClicked = output<void>();
  readonly disableClicked = output<void>();
  readonly pauseClicked = output<void>();
  readonly resumeClicked = output<void>();
  readonly refreshClicked = output<void>();
  readonly configSaved = output<StrategyConfigPatch>();
}
