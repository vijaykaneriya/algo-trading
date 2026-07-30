import type { HttpInterceptorFn } from '@angular/common/http';
import { inject } from '@angular/core';
import { TokenService } from '@core/auth/token.service';

/**
 * Attaches `Authorization: Bearer <token>` to every outgoing request
 * that has a persisted access token — components/services never read a
 * token themselves to do this (see TokenService's docstring on why
 * nothing else should touch token storage directly). A request made
 * before any login (or after logout) simply gets no header; the backend
 * deciding that's a 401 is what errorInterceptor reacts to, not this
 * interceptor pre-emptively blocking the request.
 */
export const authTokenInterceptor: HttpInterceptorFn = (req, next) => {
  const token = inject(TokenService).getAccessToken();

  if (!token) {
    return next(req);
  }

  return next(req.clone({ setHeaders: { Authorization: `Bearer ${token}` } }));
};
