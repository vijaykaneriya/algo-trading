import { ChangeDetectionStrategy, Component, input } from '@angular/core';

import { RelativeTimePipe } from '@shared/pipes/relative-time.pipe';
import { PercentageFormatPipe } from '@shared/pipes/percentage-format.pipe';
import type { RiskConfig } from '@features/risk-center/models/risk-config.model';

/** Read-only `RiskConfig` snapshot, sourced from `status().config` — not the separately-fetched `editableConfig` (see `RiskCenterService`'s docstring on why those two never share state). */
@Component({
  selector: 'app-risk-center-footer',
  standalone: true,
  imports: [RelativeTimePipe, PercentageFormatPipe],
  templateUrl: './risk-center-footer.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class RiskCenterFooterComponent {
  readonly lastRefreshedAt = input<Date | null>(null);
  readonly config = input<RiskConfig | null>(null);
}
