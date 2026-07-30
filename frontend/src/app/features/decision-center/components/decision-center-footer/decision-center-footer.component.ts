import { ChangeDetectionStrategy, Component, booleanAttribute, input, output } from '@angular/core';

import { ButtonComponent } from '@shared/components/button/button.component';
import { PercentageFormatPipe } from '@shared/pipes/percentage-format.pipe';
import { RelativeTimePipe } from '@shared/pipes/relative-time.pipe';

import type { DecisionConfig } from '@features/decision-center/models/decision.model';

/** Read-only `DecisionConfig` snapshot — no editing in this pass (see plan). */
@Component({
  selector: 'app-decision-center-footer',
  standalone: true,
  imports: [ButtonComponent, RelativeTimePipe, PercentageFormatPipe],
  templateUrl: './decision-center-footer.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class DecisionCenterFooterComponent {
  readonly lastRefreshedAt = input<Date | null>(null);
  readonly config = input<DecisionConfig | null>(null);
  readonly configLoading = input(false, { transform: booleanAttribute });

  readonly reloadConfigClicked = output<void>();
}
