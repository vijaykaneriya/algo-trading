import { ChangeDetectionStrategy, Component, input, booleanAttribute } from '@angular/core';

export type StatusTone = 'success' | 'warning' | 'danger' | 'info' | 'neutral';

/**
 * Generic colored-dot + label — for system/connection-style status (e.g.
 * a future "Broker: Connected" indicator), not a trading-domain status
 * component. Feature modules map their own domain enums to a StatusTone.
 */
@Component({
  selector: 'app-status-indicator',
  standalone: true,
  templateUrl: './status-indicator.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class StatusIndicatorComponent {
  readonly tone = input<StatusTone>('neutral');
  readonly label = input.required<string>();
  readonly pulse = input(false, { transform: booleanAttribute });
}
