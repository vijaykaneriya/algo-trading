import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';

import { CardComponent } from '@shared/components/card/card.component';
import { RelativeTimePipe } from '@shared/pipes/relative-time.pipe';
import { RiskSummaryCardComponent } from '@features/risk-center/components/risk-summary-card/risk-summary-card.component';
import type { RiskConfig } from '@features/risk-center/models/risk-config.model';
import type { RiskLimitsSnapshot } from '@features/risk-center/models/risk-limits.model';
import type { PortfolioExposureAggregate } from '@features/risk-center/models/risk-exposure.model';
import type { MarginUtilization } from '@features/risk-center/models/risk-margin.model';
import type { Wallet } from '@features/dashboard/models/broker.model';
import type { RiskLevel } from '@features/risk-center/utils/risk-level.util';

/**
 * All 13 cards the spec asks for, every one visible in the same grid.
 * See this feature's README "Known data gaps" for the full real /
 * real-derived / unavailable / not-applicable classification — nothing
 * here computes a pass/fail/warning judgment by comparing two numbers
 * against each other (that would cross into risk calculation); "Daily
 * Risk Used %" and "Margin Utilization %" are plain arithmetic ratios
 * of two already-real numbers, displayed for the operator to interpret.
 */
@Component({
  selector: 'app-risk-summary-cards',
  standalone: true,
  imports: [RiskSummaryCardComponent, CardComponent, RelativeTimePipe],
  templateUrl: './risk-summary-cards.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class RiskSummaryCardsComponent {
  readonly riskLevel = input<RiskLevel | null>(null);
  readonly latestRiskScore = input<number | null>(null);
  readonly wallet = input<Wallet | null>(null);
  readonly marginUtilization = input<MarginUtilization | null>(null);
  readonly limits = input<RiskLimitsSnapshot | null>(null);
  readonly config = input<RiskConfig | null>(null);
  readonly exposure = input.required<PortfolioExposureAggregate>();
  readonly violationsRecorded = input<number | null>(null);
  readonly lastRefreshedAt = input<Date | null>(null);

  protected readonly dailyRiskUsedPercent = computed(() => {
    const config = this.config();
    const limits = this.limits();
    if (!config || !limits || config.maxDailyLoss <= 0) return null;
    return ((config.maxDailyLoss - limits.remainingDailyLoss) / config.maxDailyLoss) * 100;
  });

  protected readonly strategyCount = computed(() => this.exposure().byStrategy.length);
}
