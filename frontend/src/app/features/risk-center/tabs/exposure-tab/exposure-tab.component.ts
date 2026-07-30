import { DecimalPipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, input } from '@angular/core';

import { PercentageFormatPipe } from '@shared/pipes/percentage-format.pipe';
import type { PortfolioExposureAggregate } from '@features/risk-center/models/risk-exposure.model';
import type { RiskLimitsSnapshot } from '@features/risk-center/models/risk-limits.model';

/**
 * By-instrument/strategy/underlying breakdowns are client-derived
 * (`aggregateExposure()`), clearly labeled. The portfolio exposure %
 * banner is genuinely backend-computed — kept visually separate so it's
 * never confused with the derived numbers below it. Long/Short and
 * Sector are rendered as plain, undimmed "N/A" text, NOT the same
 * "unavailable" treatment as a real gap — they will never populate
 * because the concepts don't apply to this platform.
 */
@Component({
  selector: 'app-exposure-tab',
  standalone: true,
  imports: [PercentageFormatPipe, DecimalPipe],
  templateUrl: './exposure-tab.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ExposureTabComponent {
  readonly exposure = input.required<PortfolioExposureAggregate>();
  readonly limits = input<RiskLimitsSnapshot | null>(null);
}
