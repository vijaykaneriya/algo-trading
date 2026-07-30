import type { OnChanges, SimpleChanges } from '@angular/core';
import { ChangeDetectionStrategy, Component, computed, input, output, signal } from '@angular/core';

import { CardComponent } from '@shared/components/card/card.component';
import { ButtonComponent } from '@shared/components/button/button.component';
import type { StrategyConfig, StrategyConfigPatch } from '@features/strategy/models/strategy.model';

/** Real values only — matches core/config.py's decision_allowed_sessions setting (plus "ANY", the strategy-default session, which isn't session-gated). */
const TRADING_SESSIONS = ['ANY', 'OPENING', 'MORNING', 'MID_SESSION', 'AFTERNOON', 'CLOSING'] as const;
/** Matches core/config.py's `trading_mode: Literal["PAPER", "LIVE"]` — the only two values the backend itself recognizes. */
const EXECUTION_MODES = ['PAPER', 'LIVE'] as const;

/**
 * Editable strategy parameters. Client-side range checks mirror
 * StrategyRegistryService's own validation (priority >= 0, max_positions
 * >= 1, max_trades_per_day >= 1, cooldown_seconds >= 0) purely so the
 * Save button doesn't submit an obviously-invalid request — "parameter
 * validation must be performed by the backend" still holds: the PATCH
 * request is re-validated there regardless, and its error is what
 * ultimately surfaces via NotificationService.error() if this check is
 * ever out of sync.
 */
@Component({
  selector: 'app-strategy-configuration',
  standalone: true,
  imports: [CardComponent, ButtonComponent],
  templateUrl: './strategy-configuration.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class StrategyConfigurationComponent implements OnChanges {
  readonly config = input<StrategyConfig | null>(null);
  readonly saving = input(false);

  readonly saved = output<StrategyConfigPatch>();

  protected readonly tradingSessions = TRADING_SESSIONS;
  protected readonly executionModes = EXECUTION_MODES;

  protected readonly priority = signal(0);
  protected readonly maxPositions = signal(1);
  protected readonly maxTradesPerDay = signal(1);
  protected readonly tradingSession = signal<string>('ANY');
  protected readonly riskProfile = signal('STANDARD');
  protected readonly cooldownSeconds = signal(0);
  protected readonly executionMode = signal<string>('PAPER');

  protected readonly isValid = computed(
    () => this.priority() >= 0 && this.maxPositions() >= 1 && this.maxTradesPerDay() >= 1 && this.cooldownSeconds() >= 0,
  );

  protected readonly isDirty = computed(() => {
    const c = this.config();
    if (!c) return false;
    return (
      c.priority !== this.priority() ||
      c.maxPositions !== this.maxPositions() ||
      c.maxTradesPerDay !== this.maxTradesPerDay() ||
      c.tradingSession !== this.tradingSession() ||
      c.riskProfile !== this.riskProfile() ||
      c.cooldownSeconds !== this.cooldownSeconds() ||
      c.executionMode !== this.executionMode()
    );
  });

  ngOnChanges(changes: SimpleChanges): void {
    if ('config' in changes) {
      this.resetForm();
    }
  }

  protected resetForm(): void {
    const c = this.config();
    this.priority.set(c?.priority ?? 0);
    this.maxPositions.set(c?.maxPositions ?? 1);
    this.maxTradesPerDay.set(c?.maxTradesPerDay ?? 1);
    this.tradingSession.set(c?.tradingSession ?? 'ANY');
    this.riskProfile.set(c?.riskProfile ?? 'STANDARD');
    this.cooldownSeconds.set(c?.cooldownSeconds ?? 0);
    this.executionMode.set(c?.executionMode ?? 'PAPER');
  }

  protected save(): void {
    if (!this.isValid() || !this.isDirty()) {
      return;
    }
    this.saved.emit({
      priority: this.priority(),
      maxPositions: this.maxPositions(),
      maxTradesPerDay: this.maxTradesPerDay(),
      tradingSession: this.tradingSession(),
      riskProfile: this.riskProfile(),
      cooldownSeconds: this.cooldownSeconds(),
      executionMode: this.executionMode(),
    });
  }

  protected onPriorityInput(event: Event): void {
    this.priority.set(Number((event.target as HTMLInputElement).value) || 0);
  }

  protected onMaxPositionsInput(event: Event): void {
    this.maxPositions.set(Number((event.target as HTMLInputElement).value) || 0);
  }

  protected onMaxTradesPerDayInput(event: Event): void {
    this.maxTradesPerDay.set(Number((event.target as HTMLInputElement).value) || 0);
  }

  protected onCooldownSecondsInput(event: Event): void {
    this.cooldownSeconds.set(Number((event.target as HTMLInputElement).value) || 0);
  }

  protected onTradingSessionChange(event: Event): void {
    this.tradingSession.set((event.target as HTMLSelectElement).value);
  }

  protected onExecutionModeChange(event: Event): void {
    this.executionMode.set((event.target as HTMLSelectElement).value);
  }

  protected onRiskProfileInput(event: Event): void {
    this.riskProfile.set((event.target as HTMLInputElement).value);
  }
}
