import type { HttpInterceptorFn } from '@angular/common/http';
import { inject } from '@angular/core';
import { ConfigurationService } from '@core/services/configuration.service';

function isAbsoluteUrl(url: string): boolean {
  return /^https?:\/\//i.test(url);
}

/**
 * Resolves every relative request URL (anything ApiService issues)
 * against ConfigurationService.apiBaseUrl. Absolute URLs (http:// or
 * https://, e.g. a future third-party call) pass through untouched —
 * this only ever prepends, never rewrites.
 */
export const baseUrlInterceptor: HttpInterceptorFn = (req, next) => {
  if (isAbsoluteUrl(req.url)) {
    return next(req);
  }

  const config = inject(ConfigurationService);
  const base = config.apiBaseUrl.replace(/\/+$/, '');
  const suffix = req.url.replace(/^\/+/, '');
  return next(req.clone({ url: `${base}/${suffix}` }));
};
