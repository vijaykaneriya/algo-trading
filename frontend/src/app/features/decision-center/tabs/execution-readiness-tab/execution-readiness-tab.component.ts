import { ChangeDetectionStrategy, Component, booleanAttribute, input, output } from '@angular/core';

import { ButtonComponent } from '@shared/components/button/button.component';
import { SkeletonLoaderComponent } from '@shared/components/skeleton-loader/skeleton-loader.component';
import { RelativeTimePipe } from '@shared/pipes/relative-time.pipe';
import type { DecisionCorrelation } from '@features/decision-center/models/decision-row.model';
import type { ExecutionResult } from '@features/decision-center/models/execution-readiness.model';

/**
 * Matched by symbol + a time window — meaningfully stronger than the
 * Risk tab's time-only match (see `ExecutionResultResponse.symbol`), but
 * still not an authoritative link: there is no shared ID with `Decision`
 * either. "Queue position" / "broker availability" have no backend
 * concept at all — those render honest-empty even when a match is found.
 */
@Component({
  selector: 'app-execution-readiness-tab',
  standalone: true,
  imports: [ButtonComponent, SkeletonLoaderComponent, RelativeTimePipe],
  templateUrl: './execution-readiness-tab.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ExecutionReadinessTabComponent {
  readonly correlation = input.required<DecisionCorrelation<ExecutionResult>>();
  readonly loading = input(false, { transform: booleanAttribute });

  readonly recheckClicked = output<void>();
}
