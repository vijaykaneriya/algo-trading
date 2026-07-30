import type { HttpInterceptorFn } from '@angular/common/http';

/**
 * PLACEHOLDER — not registered in app.config.ts's interceptor chain yet.
 * Future shape: catch a 401 from errorInterceptor's upstream response,
 * attempt a silent token refresh, retry the original request once. Needs
 * an AuthService/TokenStore to exist first (this step doesn't build
 * authentication).
 */
export const refreshTokenInterceptor: HttpInterceptorFn = (req, next) => next(req);
