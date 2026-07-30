import type { HttpInterceptorFn } from '@angular/common/http';
import { inject } from '@angular/core';
import { tap } from 'rxjs';
import { LoggerService } from '@core/services/logger.service';

/** Logs every outgoing request and its outcome — debug-level, so it's silent in production (see LoggerService). */
export const loggingInterceptor: HttpInterceptorFn = (req, next) => {
  const logger = inject(LoggerService);
  const startedAt = performance.now();

  logger.debug(`HTTP → ${req.method} ${req.urlWithParams}`);

  return next(req).pipe(
    tap({
      next: (event) => {
        if (event.type === 4) {
          // HttpEventType.Response
          const elapsedMs = Math.round(performance.now() - startedAt);
          logger.debug(`HTTP ← ${req.method} ${req.urlWithParams} (${elapsedMs}ms)`);
        }
      },
      error: (error: unknown) => {
        const elapsedMs = Math.round(performance.now() - startedAt);
        logger.warn(`HTTP ✕ ${req.method} ${req.urlWithParams} (${elapsedMs}ms)`, error);
      },
    }),
  );
};
