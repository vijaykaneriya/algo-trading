import { Injectable, inject } from '@angular/core';
import { StorageService } from '@core/services/storage.service';
import { STORAGE_KEYS } from '@core/constants/storage-keys.constants';
import { AUTH_CONSTANTS } from '@core/constants/auth.constants';
import { jwtExpiryMs } from '@shared/utilities/jwt.utils';
import type { AuthTokens } from '@core/models/auth-tokens.model';

/**
 * The only place tokens are read from/written to storage — nothing
 * outside this service (not AuthService, not a component, not an
 * interceptor) should touch STORAGE_KEYS.accessToken/refreshToken
 * directly, so a component can never accidentally read/log/display a
 * raw token.
 *
 * Storage tier (localStorage vs. sessionStorage) follows the "Remember
 * Me" choice made at login: checked → localStorage (survives a browser
 * restart); unchecked → sessionStorage (gone once the tab/browser
 * closes). The `rememberMe` flag itself always lives in localStorage
 * (it's a preference, not a secret) so `clear()`/a later `getAccessToken()`
 * know which tier to look in without a token already in hand.
 */
@Injectable({ providedIn: 'root' })
export class TokenService {
  private readonly storage = inject(StorageService);

  setTokens(tokens: AuthTokens, rememberMe: boolean): void {
    this.storage.set(STORAGE_KEYS.rememberMe, rememberMe);
    const expiresAt = tokens.expiresAt ?? jwtExpiryMs(tokens.accessToken) ?? undefined;

    this.storage.set(STORAGE_KEYS.accessToken, tokens.accessToken, rememberMe);
    if (tokens.refreshToken) {
      this.storage.set(STORAGE_KEYS.refreshToken, tokens.refreshToken, rememberMe);
    }
    if (expiresAt !== undefined) {
      this.storage.set(STORAGE_KEYS.tokenExpiresAt, expiresAt, rememberMe);
    }
  }

  getAccessToken(): string | null {
    return this.storage.get<string | null>(STORAGE_KEYS.accessToken, null, this.isRemembered());
  }

  getRefreshToken(): string | null {
    return this.storage.get<string | null>(STORAGE_KEYS.refreshToken, null, this.isRemembered());
  }

  getExpiresAt(): number | null {
    return this.storage.get<number | null>(STORAGE_KEYS.tokenExpiresAt, null, this.isRemembered());
  }

  hasAccessToken(): boolean {
    return this.getAccessToken() !== null;
  }

  /** `true` when the access token's known `expiresAt` has passed (minus a small buffer). Unknown expiry ("no exp claim, no expiresIn") is treated as not-expired — the backend's own 401 is the real backstop. */
  isExpired(): boolean {
    const expiresAt = this.getExpiresAt();
    if (expiresAt === null) {
      return false;
    }
    return Date.now() >= expiresAt - AUTH_CONSTANTS.tokenExpiryBufferMs;
  }

  clear(): void {
    this.storage.removeFromBoth(STORAGE_KEYS.accessToken);
    this.storage.removeFromBoth(STORAGE_KEYS.refreshToken);
    this.storage.removeFromBoth(STORAGE_KEYS.tokenExpiresAt);
    this.storage.remove(STORAGE_KEYS.rememberMe);
  }

  private isRemembered(): boolean {
    return this.storage.get(STORAGE_KEYS.rememberMe, true);
  }
}
