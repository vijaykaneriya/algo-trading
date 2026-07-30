import { ChangeDetectionStrategy, Component, input } from '@angular/core';

import { RelativeTimePipe } from '@shared/pipes/relative-time.pipe';
import { ConfidenceBadgeComponent } from '@features/decision-center/components/confidence-badge/confidence-badge.component';
import { DecisionStatusBadgeComponent } from '@features/decision-center/components/decision-status-badge/decision-status-badge.component';
import type { Decision } from '@features/decision-center/models/decision.model';

/** Fields already on the selected `Decision` — no extra network call. */
@Component({
  selector: 'app-overview-tab',
  standalone: true,
  imports: [DecisionStatusBadgeComponent, ConfidenceBadgeComponent, RelativeTimePipe],
  templateUrl: './overview-tab.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class OverviewTabComponent {
  readonly decision = input.required<Decision>();
}
