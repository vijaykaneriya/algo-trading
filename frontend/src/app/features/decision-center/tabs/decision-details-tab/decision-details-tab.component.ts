import { ChangeDetectionStrategy, Component, input } from '@angular/core';

import { PercentageFormatPipe } from '@shared/pipes/percentage-format.pipe';
import type { Decision, DecisionConfig } from '@features/decision-center/models/decision.model';

/**
 * Full field dump plus the configured scoring weights, shown as
 * reference context only. The spec's "matched/rejected/missing
 * conditions" breakdown is deliberately not attempted here —
 * `DecisionPipeline.run()` short-circuits on the first failing rule, so
 * `decisionReasons` is confirmed to always be exactly one string; there
 * is no itemized breakdown to render.
 */
@Component({
  selector: 'app-decision-details-tab',
  standalone: true,
  imports: [PercentageFormatPipe],
  templateUrl: './decision-details-tab.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class DecisionDetailsTabComponent {
  readonly decision = input.required<Decision>();
  readonly config = input<DecisionConfig | null>(null);
}
