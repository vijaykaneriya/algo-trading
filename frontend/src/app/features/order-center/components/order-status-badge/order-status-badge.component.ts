import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';

import { BadgeComponent, type BadgeVariant } from '@shared/components/badge/badge.component';
import type { StatusTone } from '@shared/components/status-indicator/status-indicator.component';
import type { OrderStatus } from '@features/dashboard/models/broker.model';
import { toneForOrderStatus } from '@features/order-center/utils/order-status.util';

const VARIANT_BY_TONE: Record<StatusTone, BadgeVariant> = {
  success: 'success',
  warning: 'warning',
  danger: 'danger',
  info: 'info',
  neutral: 'secondary',
};

/** The one place a raw OrderStatus is rendered — reused by the order table and the detail dialog. */
@Component({
  selector: 'app-order-status-badge',
  standalone: true,
  imports: [BadgeComponent],
  template: `<app-badge [variant]="variant()">{{ status() }}</app-badge>`,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class OrderStatusBadgeComponent {
  readonly status = input.required<OrderStatus>();

  protected readonly variant = computed(() => VARIANT_BY_TONE[toneForOrderStatus(this.status())]);
}
