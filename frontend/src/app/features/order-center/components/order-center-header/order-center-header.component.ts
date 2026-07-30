import { ChangeDetectionStrategy, Component, booleanAttribute, input, output } from '@angular/core';

import { ButtonComponent } from '@shared/components/button/button.component';
import { StatusIndicatorComponent } from '@shared/components/status-indicator/status-indicator.component';
import { RelativeTimePipe } from '@shared/pipes/relative-time.pipe';

/**
 * Owns the one honest "how live is this" signal for the whole feature.
 * Deliberately does NOT render the shared `ConnectionStatusIndicatorComponent`
 * — that reflects app-wide WebSocket state (which may legitimately say
 * "Connected" because `'strategy'`/`'market'` work), and showing it here
 * would falsely imply order data updates in real time. There is no
 * `'order'`/`'broker'` WebSocket broadcast — see `OrderCenterService`.
 */
@Component({
  selector: 'app-order-center-header',
  standalone: true,
  imports: [ButtonComponent, StatusIndicatorComponent, RelativeTimePipe],
  templateUrl: './order-center-header.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class OrderCenterHeaderComponent {
  readonly lastRefreshedAt = input<Date | null>(null);
  readonly loading = input(false, { transform: booleanAttribute });
  readonly autoPollEnabled = input(false, { transform: booleanAttribute });
  readonly pollIntervalMs = input(10_000);

  readonly refreshClicked = output<void>();
  readonly autoPollToggled = output<boolean>();
}
