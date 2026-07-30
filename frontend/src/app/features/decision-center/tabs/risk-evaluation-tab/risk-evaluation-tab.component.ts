import { ChangeDetectionStrategy, Component, booleanAttribute, input, output } from '@angular/core';

import { ButtonComponent } from '@shared/components/button/button.component';
import { SkeletonLoaderComponent } from '@shared/components/skeleton-loader/skeleton-loader.component';
import { PercentageFormatPipe } from '@shared/pipes/percentage-format.pipe';
import { RelativeTimePipe } from '@shared/pipes/relative-time.pipe';
import type { DecisionCorrelation } from '@features/decision-center/models/decision-row.model';
import type { RiskEvaluation } from '@features/decision-center/models/risk-evaluation.model';

/**
 * `RiskDecisionResponse` carries no symbol/strategy field at all — the
 * Risk Management Engine is a genuinely separate, uncorrelated system.
 * The match below is time-only, the weakest heuristic this feature uses,
 * and is disclosed prominently rather than presented as authoritative.
 */
@Component({
  selector: 'app-risk-evaluation-tab',
  standalone: true,
  imports: [ButtonComponent, SkeletonLoaderComponent, PercentageFormatPipe, RelativeTimePipe],
  templateUrl: './risk-evaluation-tab.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class RiskEvaluationTabComponent {
  readonly correlation = input.required<DecisionCorrelation<RiskEvaluation>>();
  readonly loading = input(false, { transform: booleanAttribute });

  readonly recheckClicked = output<void>();
}
