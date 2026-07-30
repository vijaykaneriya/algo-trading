import type { HttpInterceptorFn } from '@angular/common/http';
import { inject } from '@angular/core';
import { timeout } from 'rxjs';
import { ConfigurationService } from '@core/services/configuration.service';

/** Applies ConfigurationService.httpTimeoutMs to every request — a hung backend call fails fast instead of spinning forever. */
export const timeoutInterceptor: HttpInterceptorFn = (req, next) => {
  const config = inject(ConfigurationService);
  return next(req).pipe(timeout(config.httpTimeoutMs));
};
