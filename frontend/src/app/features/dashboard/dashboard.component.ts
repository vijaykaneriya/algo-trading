import type { OnInit } from '@angular/core';
import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';

import { PageContainerComponent } from '@shared/components/page-container/page-container.component';
import type { StatusTone } from '@shared/components/status-indicator/status-indicator.component';
import { NotificationService } from '@core/services/notification.service';
import { humanizeEnum } from '@shared/utilities/string.utils';
import type { ApiError } from '@core/models/api-error.model';

import { DashboardService } from '@features/dashboard/services/dashboard.service';
import { DashboardToolbarComponent } from '@features/dashboard/components/dashboard-toolbar/dashboard-toolbar.component';
import { TradingModeSwitchComponent } from '@features/dashboard/components/trading-mode-switch/trading-mode-switch.component';
import type { TradingMode } from '@features/dashboard/models/broker.model';
import type { OrchestratorState } from '@features/dashboard/models/orchestrator.model';
import { StatusCardComponent } from '@features/dashboard/components/status-card/status-card.component';
import { MetricCardComponent } from '@features/dashboard/components/metric-card/metric-card.component';
import type { MetricTone } from '@features/dashboard/components/metric-card/metric-card.component';
import { SystemHealthComponent } from '@features/dashboard/components/system-health/system-health.component';
import { RecentTradesComponent } from '@features/dashboard/components/recent-trades/recent-trades.component';
import { RecentOrdersComponent } from '@features/dashboard/components/recent-orders/recent-orders.component';
import { RecentEventsComponent } from '@features/dashboard/components/recent-events/recent-events.component';
import { QuickActionsComponent } from '@features/dashboard/components/quick-actions/quick-actions.component';
import { PnlTrendChartComponent } from '@features/dashboard/components/pnl-trend-chart/pnl-trend-chart.component';
import { TradeDistributionChartComponent } from '@features/dashboard/components/trade-distribution-chart/trade-distribution-chart.component';
import { OrderStatusChartComponent } from '@features/dashboard/components/order-status-chart/order-status-chart.component';
import {
  labelForBoolean,
  marketConnectionLabel,
  orchestratorStateLabel,
  toneForStatus,
  type DashboardStatusLabel,
} from '@features/dashboard/utils/status-tone.util';

const SAFE_TRADING_MODE_SWITCH_STATES: ReadonlySet<OrchestratorState> = new Set(['READY', 'STOPPED', 'FAILED']);

/**
 * The operational command-center page — see
 * `features/dashboard/README.md` for the full architecture. This
 * component itself does no fetching and no business logic: it injects
 * `DashboardService` (provided at the route level — see app.routes.ts)
 * for raw data, derives presentation-only values (which tone a status
 * gets, a "3/6 running" summary string) as computed signals, and
 * composes the section components with those. Every actual API call
 * lives in DashboardService; every number the operator ultimately reads
 * traces back to a specific verified backend field — see that service
 * and the models under `features/dashboard/models/`.
 */
@Component({
  selector: 'app-dashboard',
  standalone: true,
  imports: [
    PageContainerComponent,
    DashboardToolbarComponent,
    TradingModeSwitchComponent,
    StatusCardComponent,
    MetricCardComponent,
    SystemHealthComponent,
    RecentTradesComponent,
    RecentOrdersComponent,
    RecentEventsComponent,
    QuickActionsComponent,
    PnlTrendChartComponent,
    TradeDistributionChartComponent,
    OrderStatusChartComponent,
  ],
  providers: [DashboardService],
  templateUrl: './dashboard.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class DashboardComponent implements OnInit {
  protected readonly dashboard = inject(DashboardService);
  private readonly notifications = inject(NotificationService);

  // ── Top row ──────────────────────────────────────────────────────
  protected readonly appStatusLabel = computed<DashboardStatusLabel>(() => {
    const status = this.dashboard.orchestratorStatus();
    return status ? orchestratorStateLabel(status.state) : 'Unknown';
  });
  protected readonly appStatusTone = computed<StatusTone>(() => toneForStatus(this.appStatusLabel()));
  protected readonly appStatusDetail = computed(() => {
    const status = this.dashboard.orchestratorStatus();
    return status?.trading_enabled ? 'Trading enabled' : 'Trading disabled';
  });

  protected readonly brokerStatusLabel = computed<DashboardStatusLabel>(() =>
    labelForBoolean(this.dashboard.orchestratorHealth()?.broker_connected, 'Healthy', 'Disconnected'),
  );
  protected readonly brokerStatusTone = computed<StatusTone>(() => toneForStatus(this.brokerStatusLabel()));

  // Mode switching is only safe while the orchestrator is idle — mirrors the
  // backend's own SAFE_BROKER_SWITCH_STATES guard in change_mode (belt-and-braces,
  // not the sole gate: the backend rejects with 409 regardless of this check).
  protected readonly canSwitchTradingMode = computed(() => {
    const state = this.dashboard.orchestratorStatus()?.state;
    return state === undefined || state === null || SAFE_TRADING_MODE_SWITCH_STATES.has(state);
  });

  protected readonly marketStatusLabel = computed<DashboardStatusLabel>(() => {
    const status = this.dashboard.marketStatus();
    return status ? marketConnectionLabel(status.state) : 'Unknown';
  });
  protected readonly marketStatusTone = computed<StatusTone>(() => toneForStatus(this.marketStatusLabel()));

  protected readonly tradingSessionText = computed(() => {
    // `tradingSession()` itself is non-null as soon as the endpoint has
    // been reached (see DashboardService), but its `session` field is
    // `null` until the Market Context Engine has run at least once —
    // both must be checked, confirmed against a real (not-yet-primed)
    // backend response, not assumed.
    const session = this.dashboard.tradingSession()?.session;
    return session ? humanizeEnum(session) : 'Unknown';
  });
  protected readonly tradingSessionTone = computed<StatusTone>(() => {
    switch (this.dashboard.tradingSession()?.trading_window) {
      case 'ALLOWED':
        return 'success';
      case 'CAUTION':
        return 'warning';
      case 'BLOCKED':
        return 'danger';
      default:
        return 'neutral';
    }
  });

  protected readonly engineSummary = computed<{ label: DashboardStatusLabel; detail: string }>(() => {
    const monitors = this.dashboard.orchestratorHealth()?.monitors;
    if (!monitors) {
      return { label: 'Unknown', detail: 'No data' };
    }
    const values = Object.values(monitors);
    const running = values.filter(Boolean).length;
    const label: DashboardStatusLabel = running === values.length ? 'Healthy' : running === 0 ? 'Critical' : 'Warning';
    return { label, detail: `${running}/${values.length} monitors running` };
  });
  protected readonly engineTone = computed<StatusTone>(() => toneForStatus(this.engineSummary().label));

  // ── Second row: P&L / margin metrics ────────────────────────────
  protected readonly netPnl = computed(() => this.dashboard.pnl()?.net_pnl ?? 0);
  protected readonly netPnlTone = computed<MetricTone>(() => toneForPnl(this.netPnl()));
  protected readonly realisedPnl = computed(() => this.dashboard.pnl()?.realised_pnl ?? 0);
  protected readonly realisedPnlTone = computed<MetricTone>(() => toneForPnl(this.realisedPnl()));
  protected readonly unrealisedPnl = computed(() => this.dashboard.pnl()?.unrealised_pnl ?? 0);
  protected readonly unrealisedPnlTone = computed<MetricTone>(() => toneForPnl(this.unrealisedPnl()));
  protected readonly availableMargin = computed(() => this.dashboard.wallet()?.available_margin ?? 0);
  protected readonly usedMargin = computed(() => this.dashboard.wallet()?.blocked_margin ?? 0);
  protected readonly todaysOrdersCount = computed(() => this.dashboard.orders().length);

  // ── Third row: position/order counts ────────────────────────────
  protected readonly openPositionsCount = computed(() => this.dashboard.openPositions().length);
  protected readonly activeTradesCount = computed(() => this.dashboard.openTrades().length);

  ngOnInit(): void {
    this.dashboard.refresh();
  }

  protected onRefresh(): void {
    this.dashboard.refresh();
  }

  protected onAutoRefreshToggled(enabled: boolean): void {
    this.dashboard.autoRefreshEnabled.set(enabled);
  }

  protected onIntervalChanged(intervalMs: number): void {
    this.dashboard.refreshIntervalMs.set(intervalMs);
  }

  protected onPause(): void {
    this.dashboard.pauseTrading().subscribe({ error: (error: ApiError) => this.notifyActionFailed('Failed to pause trading.', error) });
  }

  protected onResume(): void {
    this.dashboard.resumeTrading().subscribe({ error: (error: ApiError) => this.notifyActionFailed('Failed to resume trading.', error) });
  }

  // Start/stop/market-connect/context-refresh all additionally trigger
  // a full `refresh()` on success (unlike pause/resume, whose response
  // body already updates `orchestratorStatus` directly) — each of these
  // affects several other widgets at once (Broker/Market/Engine/System
  // Health, or Trading Session), not just the one field its own
  // response returns. See DashboardService's own docstring on why.
  protected onStart(): void {
    this.dashboard.startOrchestrator().subscribe({
      next: () => this.dashboard.refresh(),
      error: (error: ApiError) => this.notifyActionFailed('Failed to start the orchestrator.', error),
    });
  }

  protected onStop(): void {
    this.dashboard.stopOrchestrator().subscribe({
      next: () => this.dashboard.refresh(),
      error: (error: ApiError) => this.notifyActionFailed('Failed to stop the orchestrator.', error),
    });
  }

  protected onConnectMarket(): void {
    this.dashboard.connectMarketData().subscribe({
      next: () => this.dashboard.refresh(),
      error: (error: ApiError) => this.notifyActionFailed('Failed to connect the market feed.', error),
    });
  }

  protected onDisconnectMarket(): void {
    this.dashboard.disconnectMarketData().subscribe({
      next: () => this.dashboard.refresh(),
      error: (error: ApiError) => this.notifyActionFailed('Failed to disconnect the market feed.', error),
    });
  }

  protected onRefreshContext(): void {
    this.dashboard.refreshContext().subscribe({
      next: () => this.dashboard.refresh(),
      error: (error: ApiError) => this.notifyActionFailed('Failed to refresh the market context.', error),
    });
  }

  protected onTradingModeChangeConfirmed(mode: TradingMode): void {
    this.dashboard.changeTradingMode(mode).subscribe({
      next: () => this.dashboard.refresh(),
      error: (error: ApiError) => this.notifyActionFailed('Failed to switch trading mode.', error),
    });
  }

  private notifyActionFailed(fallbackMessage: string, error: ApiError): void {
    this.notifications.error(error.message || fallbackMessage);
  }
}

function toneForPnl(value: number): MetricTone {
  if (value > 0) return 'success';
  if (value < 0) return 'danger';
  return 'neutral';
}
