import { Injectable, inject, signal } from '@angular/core';
import type { Observable } from 'rxjs';
import { EMPTY, catchError, finalize, map, tap, throwError } from 'rxjs';
import { ApiService } from '@core/api/api.service';
import { TokenService } from '@core/auth/token.service';
import { UserContextService } from '@core/auth/user-context.service';
import { SessionService } from '@core/auth/session.service';
import { toAuthUser } from '@core/auth/auth-user.mapper';
import { NotificationService } from '@core/services/notification.service';
import { LoggerService } from '@core/services/logger.service';
import { NavigationService } from '@core/services/navigation.service';
import { APP_ROUTES } from '@core/constants/routes.constants';
import type { LoginCredentials, LoginResponse } from '@core/models/login-credentials.model';
import type { ApiError } from '@core/models/api-error.model';

/**
 * The one service the presentation layer (LoginComponent, guards, a
 * future header user-menu) talks to for anything authentication-shaped.
 * It orchestrates TokenService/UserContextService/SessionService rather
 * than duplicating their state — `isAuthenticated`/`currentUser`/
 * `sessionStatus` below are re-exports of signals those services own,
 * not copies, so there is exactly one place each fact lives.
 *
 * Never logs a password or token (see class-level rule in
 * LoggerService's own docstring) — only the username and pass/fail
 * outcome of an attempt.
 *
 * The request/response bodies below use snake_case keys
 * (`username_or_email`, `access_token`, ...) — this backend's platform-
 * wide JSON convention, not typical JS camelCase. Confirmed against a
 * real running server: the original camelCase version of this method
 * produced a 422 from FastAPI's request validation on every login
 * attempt, since `usernameOrEmail` never matched `LoginRequest`'s
 * `username_or_email` field. See LoginResponse/RawAuthUser's docstrings.
 */
@Injectable({ providedIn: 'root' })
export class AuthService {
  private readonly api = inject(ApiService);
  private readonly tokens = inject(TokenService);
  private readonly userContext = inject(UserContextService);
  private readonly session = inject(SessionService);
  private readonly notifications = inject(NotificationService);
  private readonly logger = inject(LoggerService);
  private readonly navigation = inject(NavigationService);

  private readonly _loading = signal(false);
  readonly loading = this._loading.asReadonly();

  readonly isAuthenticated = this.session.isAuthenticated;
  readonly sessionStatus = this.session.status;
  readonly currentUser = this.userContext.currentUser;

  /**
   * Restores any persisted session. Called once from app.config.ts's
   * `provideAppInitializer` so routing/guards never run before the
   * app knows whether a persisted token is still valid — see
   * SessionService.restore()'s own docstring for why this matters.
   */
  restoreSession(): Observable<void> {
    return this.session.restore();
  }

  login(credentials: LoginCredentials): Observable<void> {
    if (this._loading()) {
      // A second submission while one is already in flight is a no-op,
      // not a second request — the login button already disables itself
      // while loading, this is the service-layer backstop for anything
      // that calls login() some other way (e.g. a future keyboard-shortcut path).
      return EMPTY;
    }

    this._loading.set(true);
    this.logger.info(`AuthService: login attempt for '${credentials.usernameOrEmail}'`);

    return this.api
      .post<LoginResponse>('auth/login', {
        username_or_email: credentials.usernameOrEmail,
        password: credentials.password,
      })
      .pipe(
        tap((response) => {
          this.tokens.setTokens(
            {
              accessToken: response.access_token,
              refreshToken: response.refresh_token,
              expiresAt: response.expires_in ? Date.now() + response.expires_in * 1000 : undefined,
            },
            credentials.rememberMe,
          );
          this.userContext.setUser(toAuthUser(response.user));
          this.session.activate();
          this.logger.info('AuthService: login success');
        }),
        map(() => void 0),
        catchError((error: ApiError) => {
          this.logger.warn(`AuthService: login failed for '${credentials.usernameOrEmail}'`, { status: error.status });
          return throwError(() => error);
        }),
        finalize(() => this._loading.set(false)),
      );
  }

  /**
   * Clears local session state unconditionally, even if the backend
   * logout call fails or never resolves — a user pressing "Log out"
   * must always end up logged out locally, regardless of network state.
   * The backend call is fire-and-forget best-effort (invalidates the
   * refresh token server-side when it succeeds).
   */
  logout(): void {
    this.logger.info('AuthService: logout');
    this.api.post('auth/logout', {}).subscribe({ error: () => void 0 });

    this.tokens.clear();
    this.userContext.clear();
    this.session.expire('unauthenticated');
    this.notifications.clear();
    this.navigation.navigateTo(`/${APP_ROUTES.login}`);
  }
}
