import { ChangeDetectionStrategy, Component, input, output } from '@angular/core';

import { RelativeTimePipe } from '@shared/pipes/relative-time.pipe';
import { PercentageFormatPipe } from '@shared/pipes/percentage-format.pipe';
import { RiskDecisionBadgeComponent } from '@features/risk-center/components/risk-decision-badge/risk-decision-badge.component';
import type { RiskEvaluation } from '@features/decision-center/models/risk-evaluation.model';

/**
 * Clones `ConfirmDialogComponent`'s raw-Bootstrap-modal-markup pattern
 * (no ng-bootstrap), driven entirely by inputs/outputs. Shows a single
 * violation's `rule_results` breakdown only — no cross-tab correlation
 * to the Audit tab, since `RiskDecisionResponse` carries no symbol/id
 * and building a heuristic here would be guessing for its own sake, not
 * bridging a real gap the way Decision Center's cross-engine matching did.
 */
@Component({
  selector: 'app-risk-violation-detail-dialog',
  standalone: true,
  imports: [RiskDecisionBadgeComponent, RelativeTimePipe, PercentageFormatPipe],
  templateUrl: './risk-violation-detail-dialog.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class RiskViolationDetailDialogComponent {
  readonly violation = input<RiskEvaluation | null>(null);

  readonly closed = output<void>();
}
