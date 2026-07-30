import { TestBed } from '@angular/core/testing';
import { UrlTree, provideRouter, type RouterStateSnapshot } from '@angular/router';
import { provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { authGuard } from '@core/guards/auth.guard';
import { SessionService } from '@core/auth/session.service';
import { provideTestAppEnvironment } from '@core/testing/app-environment.testing';

describe('authGuard', () => {
  let session: SessionService;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideTestAppEnvironment(), provideHttpClient(), provideHttpClientTesting(), provideRouter([])],
    });
    session = TestBed.inject(SessionService);
  });

  function run(url = '/protected') {
    return TestBed.runInInjectionContext(() => authGuard({} as never, { url } as RouterStateSnapshot));
  }

  it('allows navigation when authenticated', () => {
    session.activate();
    expect(run()).toBe(true);
  });

  it('redirects to /login with the attempted URL preserved when not authenticated', () => {
    session.expire('unauthenticated');
    const result = run('/protected/page');
    expect(result instanceof UrlTree).toBe(true);
    const tree = result as UrlTree;
    expect(tree.toString()).toContain('/login');
    expect(tree.queryParams['redirectTo']).toBe('/protected/page');
  });
});
