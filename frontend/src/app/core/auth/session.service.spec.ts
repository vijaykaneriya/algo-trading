import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { SessionService } from '@core/auth/session.service';
import { TokenService } from '@core/auth/token.service';
import { UserContextService } from '@core/auth/user-context.service';
import { provideTestAppEnvironment } from '@core/testing/app-environment.testing';
import type { RawAuthUser } from '@core/models/auth-user.model';

const RAW_USER: RawAuthUser = {
  id: '1',
  username: 'jdoe',
  email: 'jdoe@example.com',
  display_name: 'Jane Doe',
  roles: ['trader'],
  permissions: ['reports:view'],
};

describe('SessionService', () => {
  let service: SessionService;
  let tokens: TokenService;
  let userContext: UserContextService;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    localStorage.clear();
    sessionStorage.clear();
    TestBed.configureTestingModule({
      providers: [provideTestAppEnvironment(), provideHttpClient(), provideHttpClientTesting()],
    });
    service = TestBed.inject(SessionService);
    tokens = TestBed.inject(TokenService);
    userContext = TestBed.inject(UserContextService);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpMock.verify();
    localStorage.clear();
    sessionStorage.clear();
  });

  it('starts in the restoring status', () => {
    expect(service.status()).toBe('restoring');
    expect(service.isAuthenticated()).toBe(false);
  });

  it('restore() settles on unauthenticated immediately when there is no persisted token', (done) => {
    service.restore().subscribe(() => {
      expect(service.status()).toBe('unauthenticated');
      done();
    });
  });

  it('restore() clears an already-expired token without calling the backend', (done) => {
    tokens.setTokens({ accessToken: 'stale', expiresAt: Date.now() - 1000 }, true);
    service.restore().subscribe(() => {
      expect(service.status()).toBe('expired');
      expect(tokens.hasAccessToken()).toBe(false);
      httpMock.expectNone('auth/me');
      done();
    });
  });

  it('restore() validates a non-expired token against auth/me and restores the user on success', (done) => {
    tokens.setTokens({ accessToken: 'valid', expiresAt: Date.now() + 60_000 }, true);

    service.restore().subscribe(() => {
      expect(service.status()).toBe('authenticated');
      expect(service.isAuthenticated()).toBe(true);
      expect(userContext.displayName()).toBe('Jane Doe');
      done();
    });

    httpMock.expectOne('auth/me').flush(RAW_USER);
  });

  it('restore() clears the session when auth/me rejects the token', (done) => {
    tokens.setTokens({ accessToken: 'rejected', expiresAt: Date.now() + 60_000 }, true);

    service.restore().subscribe(() => {
      expect(service.status()).toBe('unauthenticated');
      expect(tokens.hasAccessToken()).toBe(false);
      expect(userContext.currentUser()).toBeNull();
      done();
    });

    httpMock.expectOne('auth/me').flush('Unauthorized', { status: 401, statusText: 'Unauthorized' });
  });

  it('activate() sets status to authenticated', () => {
    service.activate();
    expect(service.status()).toBe('authenticated');
  });

  it('expire() clears tokens/user and sets the given reason', () => {
    tokens.setTokens({ accessToken: 'a' }, true);
    userContext.setUser({ id: '1', username: 'x', email: 'x@x.com', displayName: 'X', roles: [], permissions: [], preferences: {} });

    service.expire('expired');

    expect(service.status()).toBe('expired');
    expect(tokens.hasAccessToken()).toBe(false);
    expect(userContext.currentUser()).toBeNull();
  });
});
