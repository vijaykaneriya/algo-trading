import { ChangeDetectionStrategy, Component, input } from '@angular/core';

import { RelativeTimePipe } from '@shared/pipes/relative-time.pipe';
import { PercentageFormatPipe } from '@shared/pipes/percentage-format.pipe';
import type { RiskConfig } from '@features/risk-center/models/risk-config.model';
import type { RiskLimitsSnapshot } from '@features/risk-center/models/risk-limits.model';

/** Full `RiskLimitsResponse` dump — a CACHED snapshot from the most recent `POST /risk/validate` call, not a live figure. `isStale`/`snapshotTimestamp` are surfaced as a persistent top banner, not a small badge, so they can't be mistaken for live data. */
@Component({
  selector: 'app-limits-tab',
  standalone: true,
  imports: [RelativeTimePipe, PercentageFormatPipe],
  templateUrl: './limits-tab.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class LimitsTabComponent {
  readonly limits = input<RiskLimitsSnapshot | null>(null);
  readonly config = input<RiskConfig | null>(null);
}
