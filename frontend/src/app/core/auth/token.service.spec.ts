import { TestBed } from '@angular/core/testing';
import { TokenService } from '@core/auth/token.service';
import { STORAGE_KEYS } from '@core/constants/storage-keys.constants';
import { AUTH_CONSTANTS } from '@core/constants/auth.constants';
import { provideTestAppEnvironment } from '@core/testing/app-environment.testing';

// header.payload.signature, payload = { "exp": <epoch seconds> }, base64url-encoded — built per-test below, not hardcoded, since exp must be relative to "now".
function fakeJwt(expSeconds: number): string {
  const payload = btoa(JSON.stringify({ exp: expSeconds })).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
  return `header.${payload}.signature`;
}

describe('TokenService', () => {
  let service: TokenService;

  beforeEach(() => {
    localStorage.clear();
    sessionStorage.clear();
    TestBed.configureTestingModule({ providers: [provideTestAppEnvironment()] });
    service = TestBed.inject(TokenService);
  });

  afterEach(() => {
    localStorage.clear();
    sessionStorage.clear();
  });

  it('has no access token initially', () => {
    expect(service.hasAccessToken()).toBe(false);
    expect(service.getAccessToken()).toBeNull();
  });

  it('setTokens with rememberMe=true persists to localStorage', () => {
    service.setTokens({ accessToken: 'abc', refreshToken: 'def' }, true);
    expect(localStorage.getItem(STORAGE_KEYS.accessToken)).toBe('"abc"');
    expect(sessionStorage.getItem(STORAGE_KEYS.accessToken)).toBeNull();
    expect(service.getAccessToken()).toBe('abc');
    expect(service.getRefreshToken()).toBe('def');
  });

  it('setTokens with rememberMe=false persists to sessionStorage, not localStorage', () => {
    service.setTokens({ accessToken: 'abc' }, false);
    expect(sessionStorage.getItem(STORAGE_KEYS.accessToken)).toBe('"abc"');
    expect(localStorage.getItem(STORAGE_KEYS.accessToken)).toBeNull();
    expect(service.getAccessToken()).toBe('abc');
  });

  it('derives expiresAt from the access token JWT exp claim when not given explicitly', () => {
    const expSeconds = Math.floor(Date.now() / 1000) + 3600;
    service.setTokens({ accessToken: fakeJwt(expSeconds) }, true);
    expect(service.getExpiresAt()).toBe(expSeconds * 1000);
    expect(service.isExpired()).toBe(false);
  });

  it('prefers an explicit expiresAt over the JWT claim', () => {
    const explicit = Date.now() + 60_000;
    service.setTokens({ accessToken: fakeJwt(Math.floor(Date.now() / 1000) + 3600), expiresAt: explicit }, true);
    expect(service.getExpiresAt()).toBe(explicit);
  });

  it('isExpired is true once past expiresAt minus the buffer', () => {
    const almostNow = Date.now() + AUTH_CONSTANTS.tokenExpiryBufferMs - 1;
    service.setTokens({ accessToken: 'abc', expiresAt: almostNow }, true);
    expect(service.isExpired()).toBe(true);
  });

  it('isExpired is false when expiresAt is unknown (no exp claim, no explicit value)', () => {
    service.setTokens({ accessToken: 'opaque-token' }, true);
    expect(service.getExpiresAt()).toBeNull();
    expect(service.isExpired()).toBe(false);
  });

  it('clear() removes tokens from both storage tiers', () => {
    service.setTokens({ accessToken: 'a', refreshToken: 'b' }, true);
    service.clear();
    expect(service.hasAccessToken()).toBe(false);
    expect(localStorage.getItem(STORAGE_KEYS.accessToken)).toBeNull();
    expect(sessionStorage.getItem(STORAGE_KEYS.accessToken)).toBeNull();
  });
});
