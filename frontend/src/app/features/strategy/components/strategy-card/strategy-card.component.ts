import { ChangeDetectionStrategy, Component, input, output } from '@angular/core';

import { StrategyStatusBadgeComponent } from '@features/strategy/components/strategy-status-badge/strategy-status-badge.component';
import type { Strategy } from '@features/strategy/models/strategy.model';

/** Compact strategy row — used for the left panel's Favorite Strategies section, a denser alternative to a full table row. */
@Component({
  selector: 'app-strategy-card',
  standalone: true,
  imports: [StrategyStatusBadgeComponent],
  templateUrl: './strategy-card.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class StrategyCardComponent {
  readonly strategy = input.required<Strategy>();
  readonly selected = input(false);

  readonly cardClicked = output<void>();
}
