import { ChangeDetectionStrategy, Component, computed, input, output } from '@angular/core';

import { CardComponent } from '@shared/components/card/card.component';
import { ButtonComponent } from '@shared/components/button/button.component';
import { InfoIconComponent } from '@shared/components/info-icon/info-icon.component';
import type { Strategy } from '@features/strategy/models/strategy.model';

/**
 * Enable/Disable/Pause/Resume/Refresh + View Details, matching the
 * dashboard's QuickActionsComponent convention: every button stays
 * visible, gated by `computed()` on the strategy's current status —
 * never conditionally removed. The gating here mirrors
 * StrategyRegistryService's `_VALID_TRANSITIONS` exactly for UX
 * purposes only; the backend re-validates every request regardless (see
 * that service's docstring) — this is presentation, not business logic.
 *
 * "View Decision" / "View Orders" / "View Trades" / "Open Scanner
 * Result" are the spec's named future/current actions with nothing real
 * to wire them to yet (no Decision/Order/Trade Management module, and
 * the Scanner route itself is still disabled scaffolding) — kept
 * visible and permanently disabled, matching this codebase's established
 * "placeholder ≠ non-functional elsewhere, genuinely inert where
 * nothing exists to wire it to" rule (dashboard's Emergency Stop/View Logs).
 */
@Component({
  selector: 'app-strategy-quick-actions',
  standalone: true,
  imports: [CardComponent, ButtonComponent, InfoIconComponent],
  templateUrl: './strategy-quick-actions.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class StrategyQuickActionsComponent {
  readonly strategy = input<Strategy | null>(null);
  readonly pendingActions = input<ReadonlySet<string>>(new Set());
  readonly refreshLoading = input(false);

  readonly enableClicked = output<void>();
  readonly disableClicked = output<void>();
  readonly pauseClicked = output<void>();
  readonly resumeClicked = output<void>();
  readonly refreshClicked = output<void>();

  protected readonly canEnable = computed(() => {
    const s = this.strategy();
    return !!s && (s.status === 'DISABLED' || s.status === 'INITIALIZING' || s.status === 'WAITING');
  });
  protected readonly canDisable = computed(() => {
    const s = this.strategy();
    return !!s && s.status !== 'DISABLED';
  });
  protected readonly canPause = computed(() => {
    const s = this.strategy();
    return !!s && (s.status === 'RUNNING' || s.status === 'WAITING');
  });
  protected readonly canResume = computed(() => this.strategy()?.status === 'PAUSED');

  private key(action: string): string {
    const name = this.strategy()?.name ?? '';
    return `${name}:${action}`;
  }

  protected readonly enableLoading = computed(() => this.pendingActions().has(this.key('enable')));
  protected readonly disableLoading = computed(() => this.pendingActions().has(this.key('disable')));
  protected readonly pauseLoading = computed(() => this.pendingActions().has(this.key('pause')));
  protected readonly resumeLoading = computed(() => this.pendingActions().has(this.key('resume')));
}
