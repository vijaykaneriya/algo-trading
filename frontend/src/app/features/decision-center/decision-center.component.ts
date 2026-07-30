import type { OnInit } from '@angular/core';
import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';

import { PageContainerComponent } from '@shared/components/page-container/page-container.component';
import { ErrorStateComponent } from '@shared/components/error-state/error-state.component';

import { DecisionCenterFooterComponent } from '@features/decision-center/components/decision-center-footer/decision-center-footer.component';
import { DecisionCenterHeaderComponent } from '@features/decision-center/components/decision-center-header/decision-center-header.component';
import { DecisionDetailDialogComponent, type DecisionDetailTabId } from '@features/decision-center/components/decision-detail-dialog/decision-detail-dialog.component';
import { DecisionSummaryCardsComponent } from '@features/decision-center/components/decision-summary-cards/decision-summary-cards.component';
import { DecisionTableComponent, DECISION_COLUMNS, type DecisionColumnKey } from '@features/decision-center/components/decision-table/decision-table.component';
import { DecisionToolbarComponent } from '@features/decision-center/components/decision-toolbar/decision-toolbar.component';
import type { DecisionFilters } from '@features/decision-center/models/decision-filters.model';
import { DecisionService } from '@features/decision-center/services/decision.service';
import { toCsv } from '@features/decision-center/utils/decision-export.util';

/**
 * The Decision Center page — an operational audit console over the
 * Decision Engine's real, in-memory-only data (see `DecisionService`'s
 * docstring and this feature's README "Known data gaps"). Holds no
 * business logic of its own: it wires user actions to `DecisionService`
 * and composes the presentational components, matching
 * `StrategyComponent`'s own composition pattern. The detail dialog +
 * its 8 tabs are added on top of this shell in a later step.
 */
@Component({
  selector: 'app-decision-center',
  standalone: true,
  imports: [
    PageContainerComponent,
    ErrorStateComponent,
    DecisionCenterHeaderComponent,
    DecisionSummaryCardsComponent,
    DecisionToolbarComponent,
    DecisionTableComponent,
    DecisionCenterFooterComponent,
    DecisionDetailDialogComponent,
  ],
  providers: [DecisionService],
  templateUrl: './decision-center.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class DecisionCenterComponent implements OnInit {
  protected readonly decisionService = inject(DecisionService);

  protected readonly visibleColumns = signal<ReadonlySet<DecisionColumnKey>>(new Set(DECISION_COLUMNS.map((c) => c.key)));

  ngOnInit(): void {
    this.decisionService.refresh();
  }

  protected onRefresh(): void {
    this.decisionService.refresh();
  }

  protected onAutoPollToggled(enabled: boolean): void {
    this.decisionService.autoPollEnabled.set(enabled);
  }

  protected onFiltersChanged(filters: DecisionFilters): void {
    this.decisionService.setFilters(filters);
  }

  protected onVisibleColumnsChanged(columns: ReadonlySet<DecisionColumnKey>): void {
    this.visibleColumns.set(columns);
  }

  protected onRowSelected(key: string): void {
    this.decisionService.select(key);
  }

  protected onExport(): void {
    const csv = toCsv(this.decisionService.filteredHistory());
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `decisions-${new Date().toISOString()}.csv`;
    link.click();
    URL.revokeObjectURL(url);
  }

  protected onReloadConfig(): void {
    this.decisionService.loadConfig();
  }

  protected onDialogClosed(): void {
    this.decisionService.select(null);
  }

  protected onTabActivated(tab: DecisionDetailTabId): void {
    if (tab === 'risk' || tab === 'timeline') {
      this.decisionService.ensureRiskHistoryLoaded();
    }
    if (tab === 'execution' || tab === 'timeline') {
      this.decisionService.ensureExecutionHistoryLoaded();
    }
    if (tab === 'audit') {
      this.decisionService.ensureAuditEntriesLoaded();
    }
    if (tab === 'strategy') {
      const decision = this.decisionService.selectedDecision();
      if (decision) {
        this.decisionService.ensureStrategySnapshotLoaded(decision.strategyName);
      }
    }
  }

  protected onRiskRecheck(): void {
    this.decisionService.reloadRiskHistory();
  }

  protected onExecutionRecheck(): void {
    this.decisionService.reloadExecutionHistory();
  }
}
