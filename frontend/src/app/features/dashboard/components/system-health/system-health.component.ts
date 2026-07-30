import { ChangeDetectionStrategy, Component, booleanAttribute, computed, input } from '@angular/core';

import { CardComponent } from '@shared/components/card/card.component';
import { HealthCardComponent } from '@features/dashboard/components/health-card/health-card.component';
import type { OrchestratorHealth } from '@features/dashboard/models/orchestrator.model';
import { labelForBoolean, toneForStatus, type DashboardStatusLabel } from '@features/dashboard/utils/status-tone.util';
import type { StatusTone } from '@shared/components/status-indicator/status-indicator.component';

interface HealthItem {
  icon: string;
  label: string;
  statusLabel: DashboardStatusLabel;
  tone: StatusTone;
  infoText: string;
}

/**
 * The spec's ten-item System Health grid. Nine of the ten map directly
 * onto a field already returned by `GET orchestrator/health` (verified
 * against `HealthResponse`/`HealthReport` — `monitors` covers
 * instrument/scanner/context/order/trade/decision); Strategy Engine
 * reuses the `decision` monitor flag (the backend's DecisionMonitor
 * wraps the signal/strategy engine together with the decision engine —
 * there is no separate signal-engine flag to read). Risk Engine has no
 * liveness signal anywhere in this response, and this step isn't adding
 * an extra API call (`GET risk/status`) just to populate one dot — it
 * shows 'Unknown' rather than a fabricated status.
 */
@Component({
  selector: 'app-system-health',
  standalone: true,
  imports: [CardComponent, HealthCardComponent],
  templateUrl: './system-health.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class SystemHealthComponent {
  readonly health = input<OrchestratorHealth | null>(null);
  readonly backendReachable = input(true, { transform: booleanAttribute });

  protected readonly items = computed<HealthItem[]>(() => {
    const health = this.health();
    const monitors = health?.monitors;

    const backendLabel = labelForBoolean(this.backendReachable(), 'Healthy', 'Offline');
    const item = (icon: string, label: string, statusLabel: DashboardStatusLabel, infoText: string): HealthItem => ({
      icon,
      label,
      statusLabel,
      tone: toneForStatus(statusLabel),
      infoText,
    });

    return [
      item('bi-hdd-network', 'Backend API', backendLabel, "Whether the dashboard's last refresh could reach the backend API at all."),
      item(
        'bi-database',
        'Database',
        labelForBoolean(health?.database_healthy, 'Healthy', 'Critical'),
        "The backend's database connection health check.",
      ),
      item(
        'bi-bank',
        'Broker',
        labelForBoolean(health?.broker_connected, 'Healthy', 'Disconnected'),
        'Whether the currently active broker (PAPER or LIVE) reports an open session.',
      ),
      item(
        'bi-broadcast',
        'Market Feed',
        labelForBoolean(health?.market_data_connected, 'Healthy', 'Disconnected'),
        "Connection state of the live market data feed from Dhan's WebSocket.",
      ),
      item(
        'bi-diagram-3',
        'Trading Orchestrator',
        labelForBoolean(health?.healthy, 'Healthy', 'Warning'),
        'Overall orchestrator health, combining database health and broker connectivity.',
      ),
      item('bi-search', 'Scanner', labelForBoolean(monitors?.scanner, 'Running', 'Stopped'), "Whether the Scanner Engine's monitor is running."),
      item(
        'bi-cpu',
        'Strategy Engine',
        labelForBoolean(monitors?.decision, 'Running', 'Stopped'),
        'Whether the Decision Monitor (which also covers the signal/strategy engine) is running.',
      ),
      item('bi-shield-check', 'Risk Engine', 'Unknown', 'No liveness signal for the Risk Engine is exposed by the backend yet.'),
      item('bi-arrow-left-right', 'Order Engine', labelForBoolean(monitors?.order, 'Running', 'Stopped'), "Whether the Order Monitor is running."),
      item('bi-briefcase', 'Trade Engine', labelForBoolean(monitors?.trade, 'Running', 'Stopped'), "Whether the Trade Monitor is running."),
    ];
  });
}
