import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { animate, style, transition, trigger } from '@angular/animations';
import type { NotificationType } from '@core/services/notification.service';
import { NotificationService } from '@core/services/notification.service';

const ICON_BY_TYPE: Record<NotificationType, string> = {
  success: 'bi-check-circle-fill',
  info: 'bi-info-circle-fill',
  warning: 'bi-exclamation-triangle-fill',
  error: 'bi-x-circle-fill',
};

/**
 * Renders NotificationService's queue as Bootstrap toasts — mounted once
 * in ShellComponent. Nothing else should render notifications; call
 * NotificationService.success()/error()/etc. from anywhere and it
 * appears here.
 *
 * The one genuine use of @angular/animations in this layout step —
 * everything else (sidebar collapse, menu chevron) is a plain CSS
 * transition, which is all they need. A toast's *entry into* /
 * *removal from* the DOM (not just a property change) is what actually
 * requires Angular's animation engine, since CSS transitions alone
 * don't run on element add/remove.
 */
@Component({
  selector: 'app-toast-host',
  standalone: true,
  templateUrl: './toast-host.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
  animations: [
    trigger('toastState', [
      transition(':enter', [
        style({ opacity: 0, transform: 'translateX(1rem)' }),
        animate('150ms ease-out', style({ opacity: 1, transform: 'translateX(0)' })),
      ]),
      transition(':leave', [animate('150ms ease-in', style({ opacity: 0, transform: 'translateX(1rem)' }))]),
    ]),
  ],
})
export class ToastHostComponent {
  protected readonly notifications = inject(NotificationService);

  protected iconFor(type: NotificationType): string {
    return ICON_BY_TYPE[type];
  }
}
