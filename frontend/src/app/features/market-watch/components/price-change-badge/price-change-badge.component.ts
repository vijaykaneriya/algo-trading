import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';

import { BadgeComponent } from '@shared/components/badge/badge.component';
import { CurrencyCompactPipe } from '@shared/pipes/currency-compact.pipe';
import { PercentageFormatPipe } from '@shared/pipes/percentage-format.pipe';
import { toneForPriceChange, toneToBadgeVariant } from '@features/market-watch/utils/market-watch-tone.util';

/** `change`/`changePercent` are `null` when the backend doesn't provide them yet (see Instrument's docstring) — shown as "—", never a fabricated 0.00. */
@Component({
  selector: 'app-price-change-badge',
  standalone: true,
  imports: [BadgeComponent, CurrencyCompactPipe, PercentageFormatPipe],
  templateUrl: './price-change-badge.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class PriceChangeBadgeComponent {
  readonly change = input<number | null>(null);
  readonly changePercent = input<number | null>(null);

  protected readonly variant = computed(() => toneToBadgeVariant(toneForPriceChange(this.change())));
}
