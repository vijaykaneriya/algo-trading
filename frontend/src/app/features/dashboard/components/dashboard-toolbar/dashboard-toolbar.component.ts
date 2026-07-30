import { ChangeDetectionStrategy, Component, booleanAttribute, input, output } from '@angular/core';

import { ButtonComponent } from '@shared/components/button/button.component';
import { RefreshIndicatorComponent } from '@features/dashboard/components/refresh-indicator/refresh-indicator.component';

export interface RefreshIntervalOption {
  label: string;
  valueMs: number;
}

export const REFRESH_INTERVAL_OPTIONS: readonly RefreshIntervalOption[] = [
  { label: '15s', valueMs: 15_000 },
  { label: '30s', valueMs: 30_000 },
  { label: '1m', valueMs: 60_000 },
  { label: '5m', valueMs: 300_000 },
];

/**
 * Sits in PageContainerComponent's `[page-toolbar]` slot — manual
 * refresh, the auto-refresh on/off switch, an interval picker, and the
 * RefreshIndicator, all in one row. Owns no state itself; every input
 * mirrors a DashboardService signal and every interaction is an output
 * DashboardComponent forwards straight to the service.
 */
@Component({
  selector: 'app-dashboard-toolbar',
  standalone: true,
  imports: [ButtonComponent, RefreshIndicatorComponent],
  templateUrl: './dashboard-toolbar.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class DashboardToolbarComponent {
  readonly loading = input(false, { transform: booleanAttribute });
  readonly lastRefreshedAt = input<Date | null>(null);
  readonly autoRefreshEnabled = input(true, { transform: booleanAttribute });
  readonly refreshIntervalMs = input(30_000);

  readonly refreshClicked = output<void>();
  readonly autoRefreshToggled = output<boolean>();
  readonly intervalChanged = output<number>();

  protected readonly intervalOptions = REFRESH_INTERVAL_OPTIONS;

  protected onIntervalChange(event: Event): void {
    const value = Number((event.target as HTMLSelectElement).value);
    this.intervalChanged.emit(value);
  }
}
