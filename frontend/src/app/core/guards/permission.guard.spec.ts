import { TestBed } from '@angular/core/testing';
import { UrlTree, provideRouter, type RouterStateSnapshot } from '@angular/router';
import { provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { permissionGuard } from '@core/guards/permission.guard';
import { SessionService } from '@core/auth/session.service';
import { UserContextService } from '@core/auth/user-context.service';
import { provideTestAppEnvironment } from '@core/testing/app-environment.testing';

describe('permissionGuard', () => {
  let session: SessionService;
  let userContext: UserContextService;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideTestAppEnvironment(), provideHttpClient(), provideHttpClientTesting(), provideRouter([])],
    });
    session = TestBed.inject(SessionService);
    userContext = TestBed.inject(UserContextService);
  });

  function run(url = '/reports') {
    return TestBed.runInInjectionContext(() =>
      permissionGuard('reports:view', 'reports:export')({} as never, { url } as RouterStateSnapshot),
    );
  }

  function authenticateWith(permissions: string[]) {
    session.activate();
    userContext.setUser({
      id: '1',
      username: 'u',
      email: 'u@u.com',
      displayName: 'U',
      roles: [],
      permissions,
      preferences: {},
    });
  }

  it('redirects to /login when not authenticated', () => {
    session.expire('unauthenticated');
    const result = run();
    expect((result as UrlTree).toString()).toContain('/login');
  });

  it('allows navigation only when ALL required permissions are present', () => {
    authenticateWith(['reports:view', 'reports:export']);
    expect(run()).toBe(true);
  });

  it('redirects to /403 when missing even one required permission', () => {
    authenticateWith(['reports:view']);
    const result = run();
    expect(result instanceof UrlTree).toBe(true);
    expect((result as UrlTree).toString()).toContain('/403');
  });
});
