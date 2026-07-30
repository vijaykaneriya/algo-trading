import { ChangeDetectionStrategy, Component, input } from '@angular/core';

import { MarketStatusBadgeComponent } from '@features/risk-center/components/market-status-badge/market-status-badge.component';
import { RiskSummaryCardsComponent } from '@features/risk-center/components/risk-summary-cards/risk-summary-cards.component';
import type { Wallet } from '@features/dashboard/models/broker.model';
import type { RiskConfig } from '@features/risk-center/models/risk-config.model';
import type { RiskLimitsSnapshot } from '@features/risk-center/models/risk-limits.model';
import type { PortfolioExposureAggregate } from '@features/risk-center/models/risk-exposure.model';
import type { MarginUtilization } from '@features/risk-center/models/risk-margin.model';
import type { RiskLevel } from '@features/risk-center/utils/risk-level.util';

/** Composes the market status badge + all 13 summary cards — no fetching, purely presentational. */
@Component({
  selector: 'app-overview-tab',
  standalone: true,
  imports: [MarketStatusBadgeComponent, RiskSummaryCardsComponent],
  templateUrl: './overview-tab.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class OverviewTabComponent {
  readonly marketOpen = input<boolean | null>(null);
  readonly withinTradingHours = input<boolean | null>(null);
  readonly riskLevel = input<RiskLevel | null>(null);
  readonly latestRiskScore = input<number | null>(null);
  readonly wallet = input<Wallet | null>(null);
  readonly marginUtilization = input<MarginUtilization | null>(null);
  readonly limits = input<RiskLimitsSnapshot | null>(null);
  readonly config = input<RiskConfig | null>(null);
  readonly exposure = input.required<PortfolioExposureAggregate>();
  readonly violationsRecorded = input<number | null>(null);
  readonly lastRefreshedAt = input<Date | null>(null);
}
