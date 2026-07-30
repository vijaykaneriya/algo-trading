import { Injectable, computed, inject, signal } from '@angular/core';
import type { Observable } from 'rxjs';
import { catchError, map, of, tap } from 'rxjs';
import { ApiService } from '@core/api/api.service';
import { TokenService } from '@core/auth/token.service';
import { UserContextService } from '@core/auth/user-context.service';
import { toAuthUser } from '@core/auth/auth-user.mapper';
import { LoggerService } from '@core/services/logger.service';
import type { RawAuthUser } from '@core/models/auth-user.model';
import type { SessionStatus } from '@core/models/session-status.model';

/**
 * Owns the session's lifecycle state (not "who is the user" — that's
 * UserContextService — but "is there currently a valid, restored
 * session"). `status` starts at `'restoring'` so the app shell/guards
 * can distinguish "still checking a persisted token" from a settled
 * `'unauthenticated'` — without this, a hard refresh on a protected
 * route would flash a login redirect for a split second even for an
 * already-authenticated user, since the token hasn't been validated yet.
 */
@Injectable({ providedIn: 'root' })
export class SessionService {
  private readonly api = inject(ApiService);
  private readonly tokens = inject(TokenService);
  private readonly userContext = inject(UserContextService);
  private readonly logger = inject(LoggerService);

  private readonly _status = signal<SessionStatus>('restoring');
  readonly status = this._status.asReadonly();
  readonly isAuthenticated = computed(() => this._status() === 'authenticated');

  /**
   * Called once at app startup (see `provideAppInitializer` in
   * app.config.ts). If a token is persisted and not locally known to be
   * expired, validates it against the backend (`GET auth/me`) and
   * restores the user; otherwise clears any stale token and settles on
   * `'unauthenticated'`. Never throws — a failed restore is a normal
   * outcome (expired/revoked token, backend unreachable), not an error
   * the app startup sequence should abort on.
   */
  restore(): Observable<void> {
    if (!this.tokens.hasAccessToken()) {
      this._status.set('unauthenticated');
      return of(void 0);
    }

    if (this.tokens.isExpired()) {
      this.logger.info('SessionService: persisted token is expired, clearing session');
      this.expire('expired');
      return of(void 0);
    }

    return this.api.get<RawAuthUser>('auth/me').pipe(
      tap((raw) => {
        this.userContext.setUser(toAuthUser(raw));
        this._status.set('authenticated');
        this.logger.info('SessionService: session restored');
      }),
      map(() => void 0),
      catchError(() => {
        this.logger.info('SessionService: session restoration failed, clearing session');
        this.expire('unauthenticated');
        return of(void 0);
      }),
    );
  }

  /** Marks the session authenticated — called by AuthService right after a successful login, once tokens/user are already stored. */
  activate(): void {
    this._status.set('authenticated');
  }

  /** Clears tokens + user context and settles on `reason`. `'expired'` vs `'unauthenticated'` only affects what the login page may choose to tell the user (e.g. "your session expired" vs. a plain login form). */
  expire(reason: Extract<SessionStatus, 'expired' | 'unauthenticated'>): void {
    this.tokens.clear();
    this.userContext.clear();
    this._status.set(reason);
  }
}
