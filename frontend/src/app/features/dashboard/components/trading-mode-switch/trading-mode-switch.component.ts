import { ChangeDetectionStrategy, Component, booleanAttribute, input, output, signal } from '@angular/core';

import { ConfirmDialogComponent } from '@shared/components/confirm-dialog/confirm-dialog.component';
import type { TradingMode } from '@features/dashboard/models/broker.model';

/**
 * Sits next to DashboardToolbarComponent in PageContainerComponent's
 * `[page-toolbar]` slot — a segmented PAPER/LIVE control. Owns exactly
 * one piece of state (the confirm dialog's visibility): switching to
 * LIVE (real-money order placement) requires confirming first, switching
 * back to PAPER does not. Either way the component only ever emits an
 * already-confirmed `modeChangeConfirmed` — DashboardComponent doesn't
 * need to know a confirmation step happened.
 */
@Component({
  selector: 'app-trading-mode-switch',
  standalone: true,
  imports: [ConfirmDialogComponent],
  templateUrl: './trading-mode-switch.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class TradingModeSwitchComponent {
  readonly currentMode = input<TradingMode | null>(null);
  readonly disabled = input(false, { transform: booleanAttribute });
  readonly loading = input(false, { transform: booleanAttribute });

  readonly modeChangeConfirmed = output<TradingMode>();

  protected readonly showLiveConfirm = signal(false);

  protected onSelectPaper(): void {
    if (this.disabled() || this.loading() || this.currentMode() !== 'LIVE') {
      return;
    }
    this.modeChangeConfirmed.emit('PAPER');
  }

  protected onSelectLive(): void {
    if (this.disabled() || this.loading() || this.currentMode() !== 'PAPER') {
      return;
    }
    this.showLiveConfirm.set(true);
  }

  protected onLiveConfirmed(): void {
    this.showLiveConfirm.set(false);
    this.modeChangeConfirmed.emit('LIVE');
  }

  protected onLiveCancelled(): void {
    this.showLiveConfirm.set(false);
  }
}
