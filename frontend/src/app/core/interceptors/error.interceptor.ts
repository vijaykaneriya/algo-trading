import type { HttpInterceptorFn } from '@angular/common/http';
import { HttpErrorResponse } from '@angular/common/http';
import { inject } from '@angular/core';
import { TimeoutError, catchError, throwError } from 'rxjs';
import { NotificationService } from '@core/services/notification.service';
import { LoggerService } from '@core/services/logger.service';
import { AuthService } from '@core/auth/auth.service';
import type { ApiError } from '@core/models/api-error.model';

/**
 * `auth/login`, `auth/logout`, and `auth/me` each already own their
 * failure handling (LoginComponent shows an inline error; AuthService's
 * logout is fire-and-forget; SessionService.restore() clears the
 * session itself) — the centralized 401 → auto-logout behavior below
 * would be redundant at best (double-clearing already-cleared state)
 * and premature at worst (firing a router navigation while
 * SessionService.restore() is still resolving during app startup) if it
 * also ran for these three.
 */
function isSelfHandledAuthEndpoint(url: string): boolean {
  // `(^|\/)` (not just `\/`) so this matches both the relative path
  // ApiService issues before baseUrlInterceptor resolves it ('auth/login')
  // and the absolute URL after it does ('http://.../api/v1/auth/login').
  return /(^|\/)auth\/(login|logout|me)(\?|$)/.test(url);
}

function toApiError(error: unknown, url: string): ApiError {
  const timestamp = new Date().toISOString();

  if (error instanceof TimeoutError) {
    return { status: 0, message: 'The request timed out. Please try again.', path: url, timestamp };
  }

  if (error instanceof HttpErrorResponse) {
    if (error.status === 0) {
      return { status: 0, message: 'Unable to reach the server. Check your connection.', path: url, timestamp };
    }
    const body = error.error as { message?: string; detail?: string; fieldErrors?: Record<string, string[]> } | null;
    return {
      status: error.status,
      message: body?.message ?? error.statusText ?? 'An unexpected error occurred.',
      detail: body?.detail,
      path: url,
      timestamp,
      fieldErrors: body?.fieldErrors,
    };
  }

  return { status: 0, message: 'An unexpected error occurred.', path: url, timestamp };
}

/**
 * Converts every HTTP failure into a normalized ApiError (see that
 * model's docstring) before it reaches calling code, and surfaces a
 * user-friendly toast for anything other than a validation-style 4xx
 * (those are expected to be handled inline by the calling form/feature,
 * not blanket-toasted). Never re-throws the raw HttpErrorResponse.
 *
 * Also centralizes the two auth-specific HTTP outcomes: a 401 from any
 * endpoint OTHER than login/logout/me means the caller's token is
 * missing/invalid/expired — AuthService.logout() clears local state and
 * redirects to `/login`, so no individual feature service needs to
 * handle "was I logged out mid-request" itself. A 403 means the token
 * is valid but the action isn't permitted — that's a toast, not a
 * logout (the user is still who they were, just not allowed to do this).
 */
export const errorInterceptor: HttpInterceptorFn = (req, next) => {
  const notifications = inject(NotificationService);
  const logger = inject(LoggerService);
  const auth = inject(AuthService);

  return next(req).pipe(
    catchError((error: unknown) => {
      const apiError = toApiError(error, req.urlWithParams);
      logger.error(`HTTP error on ${req.method} ${req.urlWithParams}`, apiError);

      if (apiError.status === 401 && !isSelfHandledAuthEndpoint(req.url)) {
        logger.warn('errorInterceptor: 401 received, logging out');
        auth.logout();
      } else if (apiError.status === 403) {
        notifications.error('You do not have permission to perform this action.');
      } else {
        const isValidationError = apiError.status >= 400 && apiError.status < 500;
        if (!isValidationError) {
          notifications.error(apiError.message);
        }
      }

      return throwError(() => apiError);
    }),
  );
};
