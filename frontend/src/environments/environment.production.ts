import type { ApplicationEnvironment } from '@core/models/application-config.model';

export const environment: ApplicationEnvironment = {
  production: true,
  appName: 'Algo Trading Platform',
  appVersion: '0.1.0',
  apiBaseUrl: '/api/v1',
  wsBaseUrl: '/ws',
  debug: false,
  httpTimeoutMs: 30000,
};
