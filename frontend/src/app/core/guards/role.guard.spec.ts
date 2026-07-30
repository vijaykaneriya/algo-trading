import { TestBed } from '@angular/core/testing';
import { UrlTree, provideRouter, type RouterStateSnapshot } from '@angular/router';
import { provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { roleGuard } from '@core/guards/role.guard';
import { SessionService } from '@core/auth/session.service';
import { UserContextService } from '@core/auth/user-context.service';
import { provideTestAppEnvironment } from '@core/testing/app-environment.testing';

describe('roleGuard', () => {
  let session: SessionService;
  let userContext: UserContextService;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideTestAppEnvironment(), provideHttpClient(), provideHttpClientTesting(), provideRouter([])],
    });
    session = TestBed.inject(SessionService);
    userContext = TestBed.inject(UserContextService);
  });

  function run(url = '/admin') {
    return TestBed.runInInjectionContext(() =>
      roleGuard('administrator', 'risk-manager')({} as never, { url } as RouterStateSnapshot),
    );
  }

  function authenticateAs(roles: string[]) {
    session.activate();
    userContext.setUser({
      id: '1',
      username: 'u',
      email: 'u@u.com',
      displayName: 'U',
      roles: roles as never,
      permissions: [],
      preferences: {},
    });
  }

  it('redirects to /login when not authenticated at all', () => {
    session.expire('unauthenticated');
    const result = run();
    expect(result instanceof UrlTree).toBe(true);
    expect((result as UrlTree).toString()).toContain('/login');
  });

  it('allows navigation when the user has one of the required roles', () => {
    authenticateAs(['risk-manager']);
    expect(run()).toBe(true);
  });

  it('redirects to /403 when authenticated but missing every required role', () => {
    authenticateAs(['viewer']);
    const result = run();
    expect(result instanceof UrlTree).toBe(true);
    expect((result as UrlTree).toString()).toContain('/403');
  });
});
