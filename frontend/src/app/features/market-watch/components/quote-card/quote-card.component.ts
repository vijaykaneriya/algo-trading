import { ChangeDetectionStrategy, Component, input } from '@angular/core';

import { CurrencyCompactPipe } from '@shared/pipes/currency-compact.pipe';
import { PriceChangeBadgeComponent } from '@features/market-watch/components/price-change-badge/price-change-badge.component';
import type { Instrument } from '@features/market-watch/models/instrument.model';

/** Compact LTP/change/OHLC/volume summary for one instrument — the "Quote Summary" + "OHLC" + "Volume" parts of the spec's right panel. Fields the backend doesn't provide (see Instrument's docstring) render as "—" via CurrencyCompactPipe's own null handling, never fabricated. */
@Component({
  selector: 'app-quote-card',
  standalone: true,
  imports: [CurrencyCompactPipe, PriceChangeBadgeComponent],
  templateUrl: './quote-card.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class QuoteCardComponent {
  readonly instrument = input.required<Instrument>();
}
