import type { HttpInterceptorFn } from '@angular/common/http';
import { inject } from '@angular/core';
import { finalize } from 'rxjs';
import { LoadingService } from '@core/services/loading.service';

/**
 * Drives the global loading indicator for every request — start() on
 * dispatch, stop() unconditionally on completion (success, error, or
 * cancellation) via finalize(), so the counter can never get stuck.
 * Opt out per-request with `context: new HttpContext().set(SKIP_LOADING, true)`
 * once a caller needs that (none do yet in this step).
 */
export const loadingInterceptor: HttpInterceptorFn = (req, next) => {
  const loading = inject(LoadingService);
  loading.start();
  return next(req).pipe(finalize(() => loading.stop()));
};
