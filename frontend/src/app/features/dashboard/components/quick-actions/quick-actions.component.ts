import { ChangeDetectionStrategy, Component, booleanAttribute, computed, input, output } from '@angular/core';

import { CardComponent } from '@shared/components/card/card.component';
import { QuickActionCardComponent } from '@features/dashboard/components/quick-action-card/quick-action-card.component';
import type { OrchestratorState } from '@features/dashboard/models/orchestrator.model';
import type { MarketConnectionState } from '@features/dashboard/models/market-status.model';

const STOPPABLE_STATES: ReadonlySet<OrchestratorState> = new Set(['STARTING', 'RUNNING', 'PAUSED', 'RECOVERING']);
const STARTABLE_STATES: ReadonlySet<OrchestratorState> = new Set(['READY', 'STOPPED', 'FAILED']);
const MARKET_CONNECTED_STATES: ReadonlySet<MarketConnectionState> = new Set(['CONNECTED', 'CONNECTING', 'RECONNECTING']);

/**
 * The spec's Quick Actions row. Refresh/Start/Stop/Pause/Resume/Connect
 * Market/Disconnect Market/Refresh Context are all real, wired actions —
 * every one calls a real backend endpoint (confirmed against the actual
 * route files, not assumed; see `docs/dashboard.md`'s control-endpoint
 * reference table for the full mapping). Emergency Stop and View Logs
 * stay permanently disabled: the spec explicitly calls Emergency Stop a
 * "(placeholder)", and a Logs page is out of scope for this step
 * (nothing to view yet) — both follow this codebase's established
 * "placeholder ≠ non-functional elsewhere, but genuinely inert where
 * nothing exists to wire it to" rule (see e.g. NavigationMenuService's
 * disabled nav items).
 *
 * Every button stays visible and is disabled/enabled based on current
 * state (matching this codebase's established UI language) rather than
 * being conditionally rendered — e.g. Start and Stop are both always
 * present, only one is ever clickable at a time.
 */
@Component({
  selector: 'app-quick-actions',
  standalone: true,
  imports: [CardComponent, QuickActionCardComponent],
  templateUrl: './quick-actions.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class QuickActionsComponent {
  readonly orchestratorState = input<OrchestratorState | null>(null);
  readonly marketConnectionState = input<MarketConnectionState | null>(null);
  readonly refreshLoading = input(false, { transform: booleanAttribute });
  readonly pauseResumeLoading = input(false, { transform: booleanAttribute });
  readonly startStopLoading = input(false, { transform: booleanAttribute });
  readonly marketActionLoading = input(false, { transform: booleanAttribute });
  readonly contextRefreshLoading = input(false, { transform: booleanAttribute });

  readonly refreshClicked = output<void>();
  readonly pauseClicked = output<void>();
  readonly resumeClicked = output<void>();
  readonly startClicked = output<void>();
  readonly stopClicked = output<void>();
  readonly connectMarketClicked = output<void>();
  readonly disconnectMarketClicked = output<void>();
  readonly refreshContextClicked = output<void>();

  protected readonly canPause = computed(() => this.orchestratorState() === 'RUNNING');
  protected readonly canResume = computed(() => this.orchestratorState() === 'PAUSED');

  // `null` (endpoint not yet reached) counts as startable, not stoppable
  // — matches Application Status's own "Unknown state ~ nothing started
  // yet" reading (see docs/dashboard.md).
  protected readonly canStart = computed(() => {
    const state = this.orchestratorState();
    return state === null || STARTABLE_STATES.has(state);
  });
  protected readonly canStop = computed(() => {
    const state = this.orchestratorState();
    return state !== null && STOPPABLE_STATES.has(state);
  });

  protected readonly canConnectMarket = computed(() => {
    const state = this.marketConnectionState();
    return state === null || !MARKET_CONNECTED_STATES.has(state);
  });
  protected readonly canDisconnectMarket = computed(() => {
    const state = this.marketConnectionState();
    return state !== null && MARKET_CONNECTED_STATES.has(state);
  });
}
