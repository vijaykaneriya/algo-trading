import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';

import { BadgeComponent } from '@shared/components/badge/badge.component';
import type { MarketSession } from '@features/dashboard/models/market-status.model';
import { labelForMarketWatchStatus, marketWatchStatus, toneForMarketWatchStatus, toneToBadgeVariant } from '@features/market-watch/utils/market-watch-tone.util';

/** Maps the backend's wall-clock `MarketSession` (`GET context/session`) down to the spec's own status vocabulary (Open/Closed/Pre-Open/Post-Market/Holiday/Unknown) — see `market-watch-tone.util.ts` for why "Holiday" never actually appears. */
@Component({
  selector: 'app-market-status-badge',
  standalone: true,
  imports: [BadgeComponent],
  templateUrl: './market-status-badge.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class MarketStatusBadgeComponent {
  readonly session = input<MarketSession | null>(null);

  protected readonly status = computed(() => marketWatchStatus(this.session()));
  protected readonly label = computed(() => labelForMarketWatchStatus(this.status()));
  protected readonly variant = computed(() => toneToBadgeVariant(toneForMarketWatchStatus(this.status())));
}
