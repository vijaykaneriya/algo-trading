import { ChangeDetectionStrategy, Component, booleanAttribute, input, output, signal } from '@angular/core';

import { AuditTrailTabComponent } from '@features/decision-center/tabs/audit-trail-tab/audit-trail-tab.component';
import { DecisionDetailsTabComponent } from '@features/decision-center/tabs/decision-details-tab/decision-details-tab.component';
import { ExecutionReadinessTabComponent } from '@features/decision-center/tabs/execution-readiness-tab/execution-readiness-tab.component';
import { LogsTabComponent } from '@features/decision-center/tabs/logs-tab/logs-tab.component';
import { OverviewTabComponent } from '@features/decision-center/tabs/overview-tab/overview-tab.component';
import { RiskEvaluationTabComponent } from '@features/decision-center/tabs/risk-evaluation-tab/risk-evaluation-tab.component';
import { StrategyTabComponent } from '@features/decision-center/tabs/strategy-tab/strategy-tab.component';
import { TimelineTabComponent } from '@features/decision-center/tabs/timeline-tab/timeline-tab.component';

import type { Decision, DecisionConfig } from '@features/decision-center/models/decision.model';
import type { DecisionCorrelation, TimelineEntry } from '@features/decision-center/models/decision-row.model';
import type { ExecutionResult } from '@features/decision-center/models/execution-readiness.model';
import type { RiskEvaluation } from '@features/decision-center/models/risk-evaluation.model';
import type { AuditLogEntry } from '@features/dashboard/models/audit-log.model';
import type { Strategy } from '@features/strategy/models/strategy.model';

export type DecisionDetailTabId =
  | 'overview'
  | 'details'
  | 'strategy'
  | 'risk'
  | 'execution'
  | 'audit'
  | 'logs'
  | 'timeline';

const TABS: { id: DecisionDetailTabId; label: string; icon: string }[] = [
  { id: 'overview', label: 'Overview', icon: 'bi-eye' },
  { id: 'details', label: 'Decision Details', icon: 'bi-file-text' },
  { id: 'strategy', label: 'Strategy', icon: 'bi-diagram-3' },
  { id: 'risk', label: 'Risk Evaluation', icon: 'bi-shield-check' },
  { id: 'execution', label: 'Execution Readiness', icon: 'bi-arrow-left-right' },
  { id: 'audit', label: 'Audit Trail', icon: 'bi-journal-text' },
  { id: 'logs', label: 'Logs', icon: 'bi-terminal' },
  { id: 'timeline', label: 'Timeline', icon: 'bi-clock-history' },
];

/**
 * Clones `ConfirmDialogComponent`'s pattern (raw Bootstrap modal markup,
 * driven entirely by inputs/outputs, no ng-bootstrap/dialog service),
 * sized larger, with an internal Bootstrap `nav-tabs` strip switching
 * between the 8 tab components. Purely presentational — every tab's data
 * is fetched by `DecisionService` and orchestrated by
 * `DecisionCenterComponent`; this dialog only emits `tabActivated` so
 * the page can lazily trigger the right fetch the first time a tab is opened.
 */
@Component({
  selector: 'app-decision-detail-dialog',
  standalone: true,
  imports: [
    OverviewTabComponent,
    DecisionDetailsTabComponent,
    StrategyTabComponent,
    RiskEvaluationTabComponent,
    ExecutionReadinessTabComponent,
    AuditTrailTabComponent,
    LogsTabComponent,
    TimelineTabComponent,
  ],
  templateUrl: './decision-detail-dialog.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class DecisionDetailDialogComponent {
  readonly decision = input<Decision | null>(null);
  readonly config = input<DecisionConfig | null>(null);
  readonly correlatedRisk = input.required<DecisionCorrelation<RiskEvaluation>>();
  readonly correlatedExecution = input.required<DecisionCorrelation<ExecutionResult>>();
  readonly timelineEntries = input<TimelineEntry[]>([]);
  readonly riskLoading = input(false, { transform: booleanAttribute });
  readonly executionLoading = input(false, { transform: booleanAttribute });
  readonly auditEntries = input<AuditLogEntry[]>([]);
  readonly auditLoading = input(false, { transform: booleanAttribute });
  readonly strategySnapshot = input<Strategy | null>(null);
  readonly strategySnapshotLoading = input(false, { transform: booleanAttribute });

  readonly closed = output<void>();
  readonly tabActivated = output<DecisionDetailTabId>();
  readonly riskRecheckClicked = output<void>();
  readonly executionRecheckClicked = output<void>();

  protected readonly tabs = TABS;
  protected readonly activeTab = signal<DecisionDetailTabId>('overview');

  protected selectTab(tab: DecisionDetailTabId): void {
    this.activeTab.set(tab);
    this.tabActivated.emit(tab);
  }

  protected onClose(): void {
    this.activeTab.set('overview');
    this.closed.emit();
  }
}
