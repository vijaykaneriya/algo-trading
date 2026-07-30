import { ChangeDetectionStrategy, Component, booleanAttribute, computed, input, output, signal } from '@angular/core';

import { ConfirmDialogComponent } from '@shared/components/confirm-dialog/confirm-dialog.component';
import { AuditTabComponent } from '@features/order-center/tabs/audit-tab/audit-tab.component';
import { BrokerDetailsTabComponent } from '@features/order-center/tabs/broker-details-tab/broker-details-tab.component';
import { ExecutionTabComponent } from '@features/order-center/tabs/execution-tab/execution-tab.component';
import { LifecycleTabComponent } from '@features/order-center/tabs/lifecycle-tab/lifecycle-tab.component';
import { LogsTabComponent } from '@features/order-center/tabs/logs-tab/logs-tab.component';
import { OverviewTabComponent } from '@features/order-center/tabs/overview-tab/overview-tab.component';
import { TimelineTabComponent } from '@features/order-center/tabs/timeline-tab/timeline-tab.component';

import type { Order } from '@features/order-center/models/order.model';
import type { OrderEnrichment } from '@features/order-center/models/order-enrichment.model';
import type { BrokerModeStatus } from '@features/dashboard/models/broker.model';
import type { AuditLogEntry } from '@features/dashboard/models/audit-log.model';
import { isCancellable } from '@features/order-center/utils/order-status.util';

export type OrderDetailTabId = 'overview' | 'lifecycle' | 'broker' | 'execution' | 'timeline' | 'audit' | 'logs';

const TABS: { id: OrderDetailTabId; label: string; icon: string }[] = [
  { id: 'overview', label: 'Overview', icon: 'bi-eye' },
  { id: 'lifecycle', label: 'Lifecycle', icon: 'bi-diagram-2' },
  { id: 'broker', label: 'Broker Details', icon: 'bi-hdd-network' },
  { id: 'execution', label: 'Execution', icon: 'bi-lightning' },
  { id: 'timeline', label: 'Timeline', icon: 'bi-clock-history' },
  { id: 'audit', label: 'Audit', icon: 'bi-journal-text' },
  { id: 'logs', label: 'Logs', icon: 'bi-terminal' },
];

/**
 * Clones `ConfirmDialogComponent`'s pattern (raw Bootstrap modal markup,
 * no ng-bootstrap), sized larger, with an internal Bootstrap `nav-tabs`
 * strip for the 7 sub-tabs — purely presentational, every tab's data is
 * fetched by `OrderCenterService` and orchestrated by the page.
 *
 * Owns the Cancel Order confirm-gate internally (a second, nested
 * `ConfirmDialogComponent`): the Cancel button is shown only when
 * `isCancellable(order.status)` AND enrichment has resolved a real
 * `trade_id` (Cancel needs one to call `POST /execution/cancel` — even
 * a matched execution can carry a null `trade_id` per the backend
 * schema, so this checks the field directly, not just the match type).
 * Only on explicit confirmation does this component emit
 * `cancelConfirmed(tradeId)` — it never calls the service itself.
 */
@Component({
  selector: 'app-order-detail-dialog',
  standalone: true,
  imports: [
    ConfirmDialogComponent,
    OverviewTabComponent,
    LifecycleTabComponent,
    BrokerDetailsTabComponent,
    ExecutionTabComponent,
    TimelineTabComponent,
    AuditTabComponent,
    LogsTabComponent,
  ],
  templateUrl: './order-detail-dialog.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class OrderDetailDialogComponent {
  readonly order = input<Order | null>(null);
  readonly enrichment = input.required<OrderEnrichment>();
  readonly enrichmentLoading = input(false, { transform: booleanAttribute });
  readonly brokerMode = input<BrokerModeStatus | null>(null);
  readonly auditEntries = input<AuditLogEntry[]>([]);
  readonly auditLoading = input(false, { transform: booleanAttribute });
  readonly cancelling = input(false, { transform: booleanAttribute });

  readonly closed = output<void>();
  readonly tabActivated = output<OrderDetailTabId>();
  readonly recheckClicked = output<void>();
  readonly cancelConfirmed = output<string>();

  protected readonly tabs = TABS;
  protected readonly activeTab = signal<OrderDetailTabId>('overview');
  protected readonly cancelConfirmVisible = signal(false);

  protected readonly canCancel = computed(() => {
    const order = this.order();
    const tradeId = this.enrichment().detail?.tradeId;
    return !!order && isCancellable(order.status) && !!tradeId;
  });

  protected readonly cancelMessage = computed(() => {
    const order = this.order();
    if (!order) return '';
    return `This sends a real cancel request to the broker for ${order.symbol} (${order.side} ${order.quantity}) — current status ${order.status}. This cannot be undone from here, and the broker may still reject the cancel if the order has already progressed past a cancellable state.`;
  });

  protected selectTab(tab: OrderDetailTabId): void {
    this.activeTab.set(tab);
    this.tabActivated.emit(tab);
  }

  protected onClose(): void {
    this.activeTab.set('overview');
    this.closed.emit();
  }

  protected onCancelClicked(): void {
    this.cancelConfirmVisible.set(true);
  }

  protected onCancelConfirmed(): void {
    this.cancelConfirmVisible.set(false);
    const tradeId = this.enrichment().detail?.tradeId;
    if (tradeId) this.cancelConfirmed.emit(tradeId);
  }

  protected onCancelCancelled(): void {
    this.cancelConfirmVisible.set(false);
  }
}
