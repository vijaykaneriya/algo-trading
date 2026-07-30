import { ChangeDetectionStrategy, Component, booleanAttribute, input, output } from '@angular/core';

import { ButtonComponent, type ButtonVariant } from '@shared/components/button/button.component';
import { InfoIconComponent } from '@shared/components/info-icon/info-icon.component';

/** A big icon-over-label tile for the Quick Actions row — composes ButtonComponent so loading/disabled/double-submit-prevention come for free. */
@Component({
  selector: 'app-quick-action-card',
  standalone: true,
  imports: [ButtonComponent, InfoIconComponent],
  templateUrl: './quick-action-card.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class QuickActionCardComponent {
  readonly icon = input.required<string>();
  readonly label = input.required<string>();
  readonly variant = input<ButtonVariant>('outline-primary');
  readonly disabled = input(false, { transform: booleanAttribute });
  readonly loading = input(false, { transform: booleanAttribute });
  readonly infoText = input<string>();

  readonly clicked = output<void>();
}
