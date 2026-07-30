import type { Provider } from '@angular/core';
import { APP_ENVIRONMENT } from '@core/tokens/app-config.token';
import type { ApplicationEnvironment } from '@core/models/application-config.model';

/**
 * APP_ENVIRONMENT has no default provider (unlike most tokens in this
 * app) — any spec whose dependency chain reaches ConfigurationService
 * (almost everything, via LoggerService) needs this in its
 * TestBed.configureTestingModule({ providers: [...] }) array.
 */
export const TEST_APP_ENVIRONMENT: ApplicationEnvironment = {
  production: false,
  appName: 'Test App',
  appVersion: '0.0.0-test',
  apiBaseUrl: 'http://localhost/api',
  wsBaseUrl: 'ws://localhost/ws',
  debug: false,
  httpTimeoutMs: 1000,
};

export function provideTestAppEnvironment(): Provider {
  return { provide: APP_ENVIRONMENT, useValue: TEST_APP_ENVIRONMENT };
}
