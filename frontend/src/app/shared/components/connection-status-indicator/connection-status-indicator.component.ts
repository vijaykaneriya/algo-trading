import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';

import { RealtimeService } from '@core/realtime/realtime.service';
import { toneForConnectionState } from '@core/realtime/realtime-tone.util';
import { StatusIndicatorComponent } from '@shared/components/status-indicator/status-indicator.component';
import { humanizeEnum } from '@shared/utilities/string.utils';

/**
 * Header-region indicator of the single shared realtime connection's
 * state — reads `RealtimeService` only (never `ConnectionManager`
 * directly, matching "components must never directly create WebSocket
 * connections" — this component doesn't even *read* the connection
 * directly, let alone create one). Mounted in `HeaderComponent`
 * alongside `ThemeToggle`/`UserMenu`; also what actually causes
 * `RealtimeService` to be instantiated (Angular root services are lazy)
 * and its auth-driven auto-connect `effect()` to start running — see
 * that service's own docstring.
 */
@Component({
  selector: 'app-connection-status-indicator',
  standalone: true,
  imports: [StatusIndicatorComponent],
  templateUrl: './connection-status-indicator.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ConnectionStatusIndicatorComponent {
  private readonly realtime = inject(RealtimeService);

  protected readonly label = computed(() => humanizeEnum(this.realtime.connectionState()));
  protected readonly tone = computed(() => toneForConnectionState(this.realtime.connectionState()));
  protected readonly pulse = computed(() => this.realtime.connectionState() === 'connecting' || this.realtime.connectionState() === 'reconnecting');
}
