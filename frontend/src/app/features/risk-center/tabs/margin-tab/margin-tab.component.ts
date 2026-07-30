import { ChangeDetectionStrategy, Component, input } from '@angular/core';

import { PercentageFormatPipe } from '@shared/pipes/percentage-format.pipe';
import type { Wallet } from '@features/dashboard/models/broker.model';
import type { MarginUtilization } from '@features/risk-center/models/risk-margin.model';

/** `Wallet` fields are real (`GET broker/wallet`); utilization % is a real-derived client division of two real numbers. Margin Call Status has no backend concept at all. */
@Component({
  selector: 'app-margin-tab',
  standalone: true,
  imports: [PercentageFormatPipe],
  templateUrl: './margin-tab.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class MarginTabComponent {
  readonly wallet = input<Wallet | null>(null);
  readonly marginUtilization = input<MarginUtilization | null>(null);
}
