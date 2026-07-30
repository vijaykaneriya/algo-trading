import type { ErrorHandler} from '@angular/core';
import { Injectable, inject } from '@angular/core';
import { HttpErrorResponse } from '@angular/common/http';
import { LoggerService } from '@core/services/logger.service';
import { NotificationService } from '@core/services/notification.service';

/**
 * Angular's framework-level catch-all — invoked for any error thrown
 * during change detection, template evaluation, or an event handler that
 * nothing closer to the source already caught. Complements (does not
 * replace) two other layers this foundation already has:
 *   - error.interceptor.ts: normalizes HTTP failures into ApiError before
 *     they even reach here — an HttpErrorResponse only lands in this
 *     handler if something re-threw one outside that pipe.
 *   - provideBrowserGlobalErrorListeners() (app.config.ts): browser-level
 *     `window.onerror`/`unhandledrejection`, a level below Angular's own
 *     runtime.
 *
 * Never surfaces a stack trace to the user — logs the real error (full
 * detail) via LoggerService, shows only a generic, friendly toast.
 */
@Injectable()
export class GlobalErrorHandler implements ErrorHandler {
  private readonly logger = inject(LoggerService);
  private readonly notifications = inject(NotificationService);

  handleError(error: unknown): void {
    if (error instanceof HttpErrorResponse) {
      // Already normalized/logged/toasted by error.interceptor.ts for the
      // request that produced it — re-logging here would just be noise.
      return;
    }

    this.logger.error('Unhandled application error', error);
    this.notifications.error('Something went wrong. Please try again.');
  }
}
