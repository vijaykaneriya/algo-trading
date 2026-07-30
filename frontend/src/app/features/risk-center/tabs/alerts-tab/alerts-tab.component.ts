import { ChangeDetectionStrategy, Component } from '@angular/core';

import { EmptyStateComponent } from '@shared/components/empty-state/empty-state.component';

/**
 * 100% static — no API call attempted. `RiskEventType` (RISK_WARNING,
 * MARGIN_LOW, DAILY_LIMIT_REACHED, RISK_LIMIT_REACHED, RISK_APPROVED,
 * RISK_REJECTED) is computed correctly and in real time by the
 * backend's `risk_publisher.py`, but only as an in-process callback —
 * never persisted, never exposed via any route, never broadcast. There
 * is no way for the frontend to ever see a risk alert, even
 * retroactively. See this feature's README "Known data gaps."
 */
@Component({
  selector: 'app-alerts-tab',
  standalone: true,
  imports: [EmptyStateComponent],
  templateUrl: './alerts-tab.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class AlertsTabComponent {}
