import { TestBed } from '@angular/core/testing';
import { UrlTree, provideRouter } from '@angular/router';
import { provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { guestGuard } from '@core/guards/guest.guard';
import { SessionService } from '@core/auth/session.service';
import { provideTestAppEnvironment } from '@core/testing/app-environment.testing';

describe('guestGuard', () => {
  let session: SessionService;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideTestAppEnvironment(), provideHttpClient(), provideHttpClientTesting(), provideRouter([])],
    });
    session = TestBed.inject(SessionService);
  });

  function run() {
    return TestBed.runInInjectionContext(() => guestGuard({} as never, {} as never));
  }

  it('allows navigation to the login page when not authenticated', () => {
    session.expire('unauthenticated');
    expect(run()).toBe(true);
  });

  it('redirects an already-authenticated user to the app root, not a broken/404 URL', () => {
    session.activate();
    const result = run();
    expect(result instanceof UrlTree).toBe(true);
    // Regression check: an earlier version built this as
    // createUrlTree(['/', APP_ROUTES.root]) — a two-element command
    // array where the second element is '' (root's actual value) — which
    // resolves to a broken/empty segment and falls through to the 404
    // catch-all instead of '/'. Verified live in a real browser before
    // this test was added.
    expect((result as UrlTree).toString()).toBe('/');
  });
});
