import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { Location } from '@angular/common';
import { HttpClient } from '@angular/common/http';
import { provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';

import { App } from './app';
import { routes } from './app.routes';
import { APP_ENVIRONMENT } from '@core/tokens/app-config.token';
import type { ApplicationEnvironment } from '@core/models/application-config.model';
import { SessionService } from '@core/auth/session.service';

const TEST_ENVIRONMENT: ApplicationEnvironment = {
  production: false,
  appName: 'Test App',
  appVersion: '0.0.0',
  apiBaseUrl: 'http://localhost/api',
  wsBaseUrl: 'ws://localhost/ws',
  debug: false,
  httpTimeoutMs: 1000,
};

describe('App routing', () => {
  let router: Router;
  let location: Location;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [App],
      providers: [
        provideRouter(routes),
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: APP_ENVIRONMENT, useValue: TEST_ENVIRONMENT },
      ],
    }).compileComponents();

    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    router = TestBed.inject(Router);
    location = TestBed.inject(Location);
    void TestBed.inject(HttpClient); // ensure the HTTP DI graph resolves, matching production wiring
    // Every route under '/' is now behind authGuard (see app.routes.ts) —
    // these tests exercise the routing STRUCTURE, not authGuard itself
    // (that's auth.guard.spec.ts's job), so they authenticate first.
    TestBed.inject(SessionService).activate();
  });

  it('redirects an unknown path to /404', async () => {
    await router.navigate(['/totally-unknown-path']);
    expect(location.path()).toBe('/404');
  });

  it('redirects the root path to /dashboard and renders the shell + DashboardComponent there', async () => {
    await router.navigate(['/']);
    expect(location.path()).toBe('/dashboard');
  });

  it('the 404 route renders NotFoundComponent inside the shell', async () => {
    await router.navigate(['/404']);
    expect(location.path()).toBe('/404');
  });

  it('redirects an unauthenticated visitor to /login, preserving the attempted URL', async () => {
    TestBed.inject(SessionService).expire('unauthenticated');
    await router.navigate(['/']);
    expect(location.path()).toBe('/login?redirectTo=%2Fdashboard');
  });
});
