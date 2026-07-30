import type { OnInit } from '@angular/core';
import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';

import { PageContainerComponent } from '@shared/components/page-container/page-container.component';
import { ErrorStateComponent } from '@shared/components/error-state/error-state.component';

import { OrderCenterFooterComponent } from '@features/order-center/components/order-center-footer/order-center-footer.component';
import { OrderCenterHeaderComponent } from '@features/order-center/components/order-center-header/order-center-header.component';
import { OrderCenterToolbarComponent } from '@features/order-center/components/order-center-toolbar/order-center-toolbar.component';
import { OrderDetailDialogComponent, type OrderDetailTabId } from '@features/order-center/components/order-detail-dialog/order-detail-dialog.component';
import { OrderSummaryCardsComponent } from '@features/order-center/components/order-summary-cards/order-summary-cards.component';
import { OrderTableComponent } from '@features/order-center/components/order-table/order-table.component';
import type { OrderFilters } from '@features/order-center/models/order-filters.model';
import { OrderCenterService } from '@features/order-center/services/order-center.service';
import { toCsv } from '@features/order-center/utils/order-export.util';

/**
 * The Order Management Center page — an operational monitoring/audit
 * console over the Order Execution Engine's real data (see
 * `OrderCenterService`'s docstring and this feature's README "Known
 * data gaps"). Holds no business logic of its own: wires user actions to
 * `OrderCenterService` and composes the presentational components,
 * matching `RiskCenterComponent`'s own composition pattern.
 */
@Component({
  selector: 'app-order-center',
  standalone: true,
  imports: [
    PageContainerComponent,
    ErrorStateComponent,
    OrderCenterHeaderComponent,
    OrderSummaryCardsComponent,
    OrderCenterToolbarComponent,
    OrderTableComponent,
    OrderCenterFooterComponent,
    OrderDetailDialogComponent,
  ],
  providers: [OrderCenterService],
  templateUrl: './order-center.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class OrderCenterComponent implements OnInit {
  protected readonly orderCenterService = inject(OrderCenterService);

  protected readonly cancelling = signal(false);

  ngOnInit(): void {
    this.orderCenterService.refresh();
  }

  protected onRefresh(): void {
    this.orderCenterService.refresh();
  }

  protected onAutoPollToggled(enabled: boolean): void {
    this.orderCenterService.autoPollEnabled.set(enabled);
  }

  protected onFiltersChanged(filters: OrderFilters): void {
    this.orderCenterService.setFilters(filters);
  }

  protected onRowSelected(orderId: string): void {
    this.orderCenterService.select(orderId);
    const order = this.orderCenterService.selectedOrder();
    if (order) this.orderCenterService.loadEnrichmentFor(order);
  }

  protected onDialogClosed(): void {
    this.orderCenterService.select(null);
  }

  protected onTabActivated(tab: OrderDetailTabId): void {
    if (tab === 'audit') this.orderCenterService.ensureAuditEntriesLoaded();
  }

  protected onRecheckClicked(): void {
    const tradeId = this.orderCenterService.enrichment().detail?.tradeId;
    if (tradeId) {
      this.orderCenterService.recheckEnrichment(tradeId);
    } else {
      const order = this.orderCenterService.selectedOrder();
      if (order) this.orderCenterService.loadEnrichmentFor(order);
    }
  }

  protected onCancelConfirmed(tradeId: string): void {
    this.cancelling.set(true);
    this.orderCenterService.cancelOrder(tradeId).subscribe({
      next: () => this.cancelling.set(false),
      error: () => this.cancelling.set(false),
    });
  }

  protected onExport(): void {
    const csv = toCsv(this.orderCenterService.filteredOrders());
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `orders-${new Date().toISOString()}.csv`;
    link.click();
    URL.revokeObjectURL(url);
  }
}
