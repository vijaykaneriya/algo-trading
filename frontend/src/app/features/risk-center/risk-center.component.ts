import type { OnInit } from '@angular/core';
import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';

import { PageContainerComponent } from '@shared/components/page-container/page-container.component';
import { ErrorStateComponent } from '@shared/components/error-state/error-state.component';

import { RiskCenterFooterComponent } from '@features/risk-center/components/risk-center-footer/risk-center-footer.component';
import { RiskCenterHeaderComponent } from '@features/risk-center/components/risk-center-header/risk-center-header.component';
import { RiskViolationDetailDialogComponent } from '@features/risk-center/components/risk-violation-detail-dialog/risk-violation-detail-dialog.component';
import { AlertsTabComponent } from '@features/risk-center/tabs/alerts-tab/alerts-tab.component';
import { AuditTabComponent } from '@features/risk-center/tabs/audit-tab/audit-tab.component';
import { ConfigurationTabComponent } from '@features/risk-center/tabs/configuration-tab/configuration-tab.component';
import { ExposureTabComponent } from '@features/risk-center/tabs/exposure-tab/exposure-tab.component';
import { LimitsTabComponent } from '@features/risk-center/tabs/limits-tab/limits-tab.component';
import { LogsTabComponent } from '@features/risk-center/tabs/logs-tab/logs-tab.component';
import { MarginTabComponent } from '@features/risk-center/tabs/margin-tab/margin-tab.component';
import { OverviewTabComponent } from '@features/risk-center/tabs/overview-tab/overview-tab.component';
import { ViolationsTabComponent } from '@features/risk-center/tabs/violations-tab/violations-tab.component';
import type { RiskConfig } from '@features/risk-center/models/risk-config.model';
import type { RiskViolationFilters } from '@features/risk-center/models/risk-violation-filters.model';
import { RiskCenterService } from '@features/risk-center/services/risk-center.service';
import { toCsv } from '@features/risk-center/utils/risk-export.util';
import type { RiskEvaluation } from '@features/decision-center/models/risk-evaluation.model';

type RiskTabId = 'overview' | 'exposure' | 'margin' | 'limits' | 'violations' | 'alerts' | 'configuration' | 'audit' | 'logs';

const TABS: { id: RiskTabId; label: string; icon: string }[] = [
  { id: 'overview', label: 'Overview', icon: 'bi-speedometer2' },
  { id: 'exposure', label: 'Exposure', icon: 'bi-diagram-3' },
  { id: 'margin', label: 'Margin', icon: 'bi-cash-coin' },
  { id: 'limits', label: 'Limits', icon: 'bi-sliders' },
  { id: 'violations', label: 'Violations', icon: 'bi-exclamation-octagon' },
  { id: 'alerts', label: 'Alerts', icon: 'bi-bell' },
  { id: 'configuration', label: 'Configuration', icon: 'bi-gear' },
  { id: 'audit', label: 'Audit', icon: 'bi-journal-text' },
  { id: 'logs', label: 'Logs', icon: 'bi-terminal' },
];

/**
 * The Risk Management Center page — an operational monitoring/
 * configuration console over the Risk Management Engine's real data
 * (see `RiskCenterService`'s docstring and this feature's README "Known
 * data gaps"). Holds no business logic of its own: wires user actions to
 * `RiskCenterService` and composes the presentational tabs, matching
 * `DecisionCenterComponent`'s own composition pattern.
 */
@Component({
  selector: 'app-risk-center',
  standalone: true,
  imports: [
    PageContainerComponent,
    ErrorStateComponent,
    RiskCenterHeaderComponent,
    RiskCenterFooterComponent,
    RiskViolationDetailDialogComponent,
    OverviewTabComponent,
    ExposureTabComponent,
    MarginTabComponent,
    LimitsTabComponent,
    ViolationsTabComponent,
    AlertsTabComponent,
    ConfigurationTabComponent,
    AuditTabComponent,
    LogsTabComponent,
  ],
  providers: [RiskCenterService],
  templateUrl: './risk-center.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class RiskCenterComponent implements OnInit {
  protected readonly riskCenterService = inject(RiskCenterService);

  protected readonly tabs = TABS;
  protected readonly activeTab = signal<RiskTabId>('overview');
  protected readonly selectedViolation = signal<RiskEvaluation | null>(null);

  ngOnInit(): void {
    this.riskCenterService.refresh();
  }

  protected selectTab(tab: RiskTabId): void {
    this.activeTab.set(tab);
    if (tab === 'violations') this.riskCenterService.ensureViolationsLoaded();
    if (tab === 'audit') this.riskCenterService.ensureAuditEntriesLoaded();
    if (tab === 'configuration') this.riskCenterService.ensureConfigLoaded();
  }

  protected onRefresh(): void {
    this.riskCenterService.refresh();
  }

  protected onAutoPollToggled(enabled: boolean): void {
    this.riskCenterService.autoPollEnabled.set(enabled);
  }

  protected onFiltersChanged(filters: RiskViolationFilters): void {
    this.riskCenterService.setFilters(filters);
  }

  protected onViolationSelected(violation: RiskEvaluation): void {
    this.selectedViolation.set(violation);
  }

  protected onViolationDialogClosed(): void {
    this.selectedViolation.set(null);
  }

  protected onConfigSaveConfirmed(patch: Partial<RiskConfig>): void {
    this.riskCenterService.submitConfigUpdate(patch).subscribe();
  }

  protected onExport(): void {
    const csv = toCsv(this.riskCenterService.filteredViolations());
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `risk-violations-${new Date().toISOString()}.csv`;
    link.click();
    URL.revokeObjectURL(url);
  }
}
