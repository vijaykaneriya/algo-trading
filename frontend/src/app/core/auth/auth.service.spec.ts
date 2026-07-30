import { TestBed } from '@angular/core/testing';
import { provideRouter, Router } from '@angular/router';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { AuthService } from '@core/auth/auth.service';
import { TokenService } from '@core/auth/token.service';
import { UserContextService } from '@core/auth/user-context.service';
import { provideTestAppEnvironment } from '@core/testing/app-environment.testing';
import type { LoginResponse } from '@core/models/login-credentials.model';

const LOGIN_RESPONSE: LoginResponse = {
  access_token: 'access-123',
  refresh_token: 'refresh-123',
  token_type: 'bearer',
  expires_in: 3600,
  user: { id: '1', username: 'jdoe', email: 'jdoe@example.com', display_name: 'Jane Doe', roles: ['trader'], permissions: [] },
};

describe('AuthService', () => {
  let service: AuthService;
  let tokens: TokenService;
  let userContext: UserContextService;
  let httpMock: HttpTestingController;
  let router: Router;

  beforeEach(() => {
    localStorage.clear();
    sessionStorage.clear();
    TestBed.configureTestingModule({
      providers: [
        provideTestAppEnvironment(),
        provideHttpClient(),
        provideHttpClientTesting(),
        provideRouter([]),
      ],
    });
    service = TestBed.inject(AuthService);
    tokens = TestBed.inject(TokenService);
    userContext = TestBed.inject(UserContextService);
    httpMock = TestBed.inject(HttpTestingController);
    router = TestBed.inject(Router);
  });

  afterEach(() => {
    httpMock.verify();
    localStorage.clear();
    sessionStorage.clear();
  });

  it('is not authenticated and not loading initially', () => {
    expect(service.isAuthenticated()).toBe(false);
    expect(service.loading()).toBe(false);
  });

  it('login() stores tokens/user and activates the session on success', (done) => {
    service.login({ usernameOrEmail: 'jdoe', password: 'hunter22', rememberMe: true }).subscribe(() => {
      expect(service.isAuthenticated()).toBe(true);
      expect(userContext.displayName()).toBe('Jane Doe');
      expect(tokens.getAccessToken()).toBe('access-123');
      done();
    });

    const req = httpMock.expectOne('auth/login');
    expect(req.request.method).toBe('POST');
    expect(req.request.body).toEqual({ username_or_email: 'jdoe', password: 'hunter22' });
    req.flush(LOGIN_RESPONSE);
    // finalize() (which resets loading) runs as part of the subscription's
    // teardown, AFTER the subscribe() next callback above — checked here,
    // once flush()'s synchronous delivery has fully unwound, not inside it.
    expect(service.loading()).toBe(false);
  });

  it('login() sets loading=true while the request is in flight', () => {
    service.login({ usernameOrEmail: 'jdoe', password: 'hunter22', rememberMe: true }).subscribe();
    expect(service.loading()).toBe(true);
    httpMock.expectOne('auth/login').flush(LOGIN_RESPONSE);
    expect(service.loading()).toBe(false);
  });

  it('login() propagates a failure and clears loading without touching stored tokens', (done) => {
    service.login({ usernameOrEmail: 'jdoe', password: 'wrong', rememberMe: true }).subscribe({
      error: (error) => {
        expect(error.status).toBe(401);
        expect(service.isAuthenticated()).toBe(false);
        expect(tokens.hasAccessToken()).toBe(false);
        done();
      },
    });

    httpMock.expectOne('auth/login').flush({ message: 'Invalid credentials' }, { status: 401, statusText: 'Unauthorized' });
    expect(service.loading()).toBe(false);
  });

  it('login() ignores a second call while one is already in flight', () => {
    let firstCompleted = false;
    let secondEmitted = false;
    service.login({ usernameOrEmail: 'jdoe', password: 'hunter22', rememberMe: true }).subscribe(() => (firstCompleted = true));
    service.login({ usernameOrEmail: 'jdoe', password: 'hunter22', rememberMe: true }).subscribe(() => (secondEmitted = true));

    httpMock.expectOne('auth/login').flush(LOGIN_RESPONSE); // exactly one request — the second login() call made no HTTP call at all
    expect(firstCompleted).toBe(true);
    expect(secondEmitted).toBe(false);
  });

  it('logout() clears local state and navigates to /login even before the backend call resolves', () => {
    tokens.setTokens({ accessToken: 'a' }, true);
    userContext.setUser({ id: '1', username: 'x', email: 'x@x.com', displayName: 'X', roles: [], permissions: [], preferences: {} });
    const navigateSpy = spyOn(router, 'navigate').and.callThrough();

    service.logout();

    expect(tokens.hasAccessToken()).toBe(false);
    expect(userContext.currentUser()).toBeNull();
    expect(service.isAuthenticated()).toBe(false);
    expect(navigateSpy).toHaveBeenCalledWith(['/login'], jasmine.any(Object));

    httpMock.expectOne('auth/logout').flush({});
  });

  it('logout() clears local state even if the backend logout call fails', () => {
    tokens.setTokens({ accessToken: 'a' }, true);

    service.logout();

    expect(tokens.hasAccessToken()).toBe(false);
    httpMock.expectOne('auth/logout').flush('error', { status: 500, statusText: 'Server Error' });
  });
});
