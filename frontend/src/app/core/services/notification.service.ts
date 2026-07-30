import { Injectable, signal } from '@angular/core';
import { APP_CONSTANTS } from '@core/constants/app.constants';

export type NotificationType = 'success' | 'info' | 'warning' | 'error';

export interface AppNotification {
  id: number;
  type: NotificationType;
  message: string;
  durationMs: number;
}

/**
 * Generic toast/notification queue — a signal<AppNotification[]> that a
 * future toast-host component (added when a shared component needs one)
 * renders. Kept here, not in shared/components, since the queue itself
 * is state, and services are this app's home for signal-based state.
 */
@Injectable({ providedIn: 'root' })
export class NotificationService {
  private nextId = 1;
  private readonly notifications = signal<AppNotification[]>([]);

  readonly all = this.notifications.asReadonly();

  success(message: string, durationMs: number = APP_CONSTANTS.toastDurationMs): number {
    return this.push('success', message, durationMs);
  }

  info(message: string, durationMs: number = APP_CONSTANTS.toastDurationMs): number {
    return this.push('info', message, durationMs);
  }

  warning(message: string, durationMs: number = APP_CONSTANTS.toastDurationMs): number {
    return this.push('warning', message, durationMs);
  }

  error(message: string, durationMs: number = APP_CONSTANTS.toastDurationMs): number {
    return this.push('error', message, durationMs);
  }

  dismiss(id: number): void {
    this.notifications.update((list) => list.filter((n) => n.id !== id));
  }

  clear(): void {
    this.notifications.set([]);
  }

  private push(type: NotificationType, message: string, durationMs: number): number {
    const id = this.nextId++;
    this.notifications.update((list) => [...list, { id, type, message, durationMs }]);
    if (durationMs > 0) {
      setTimeout(() => this.dismiss(id), durationMs);
    }
    return id;
  }
}
