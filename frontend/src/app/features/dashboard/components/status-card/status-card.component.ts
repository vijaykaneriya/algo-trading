import { ChangeDetectionStrategy, Component, booleanAttribute, input } from '@angular/core';

import { CardComponent } from '@shared/components/card/card.component';
import { InfoIconComponent } from '@shared/components/info-icon/info-icon.component';
import { StatusIndicatorComponent, type StatusTone } from '@shared/components/status-indicator/status-indicator.component';

/**
 * Top-row tile: an icon, a title, and a StatusIndicator — Application
 * Status/Broker Status/Market Status/Trading Session/Engine Status all
 * compose this same component with different inputs. Carries no
 * knowledge of what "broker" or "market" means — the caller (via
 * status-tone.util.ts) already resolved a raw backend enum/boolean down
 * to a tone + label before this component ever sees it.
 */
@Component({
  selector: 'app-status-card',
  standalone: true,
  imports: [CardComponent, StatusIndicatorComponent, InfoIconComponent],
  templateUrl: './status-card.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class StatusCardComponent {
  readonly icon = input('bi-circle');
  readonly title = input.required<string>();
  readonly statusLabel = input.required<string>();
  readonly tone = input<StatusTone>('neutral');
  readonly detail = input<string>();
  readonly pulse = input(false, { transform: booleanAttribute });
  readonly infoText = input<string>();
}
