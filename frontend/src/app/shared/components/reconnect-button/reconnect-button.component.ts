import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';

import { RealtimeService } from '@core/realtime/realtime.service';
import { ButtonComponent } from '@shared/components/button/button.component';

/**
 * A manual-reconnect affordance — only meaningfully actionable once
 * automatic reconnection has stopped trying (`'failed'`) or the
 * connection was deliberately closed (`'disconnected'`/`'closed'`);
 * disabled the rest of the time so it can't race the automatic
 * reconnect loop `ConnectionManager` already owns.
 */
@Component({
  selector: 'app-reconnect-button',
  standalone: true,
  imports: [ButtonComponent],
  templateUrl: './reconnect-button.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ReconnectButtonComponent {
  private readonly realtime = inject(RealtimeService);

  protected readonly canReconnect = computed(() =>
    ['failed', 'disconnected', 'closed'].includes(this.realtime.connectionState()),
  );
  protected readonly isRetrying = computed(() =>
    ['connecting', 'reconnecting'].includes(this.realtime.connectionState()),
  );

  protected onClick(): void {
    this.realtime.reconnect();
  }
}
