import type { HttpInterceptorFn } from '@angular/common/http';

/** Tags every outgoing request with a per-request correlation id, for matching a request to backend logs. */
export const correlationIdInterceptor: HttpInterceptorFn = (req, next) => {
  const correlationId =
    typeof crypto !== 'undefined' && 'randomUUID' in crypto
      ? crypto.randomUUID()
      : `${Date.now()}-${Math.random().toString(36).slice(2)}`;

  return next(req.clone({ setHeaders: { 'X-Correlation-Id': correlationId } }));
};
