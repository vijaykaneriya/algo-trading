/**
 * Development environment configuration.
 *
 * Replaced by environment.production.ts in production builds via
 * angular.json's fileReplacements (see the "production" configuration).
 * Every field here matches ApplicationEnvironment (core/models) — keep
 * both environment files structurally identical.
 */
import type { ApplicationEnvironment } from '@core/models/application-config.model';

export const environment: ApplicationEnvironment = {
  production: false,
  appName: 'Algo Trading Platform',
  appVersion: '0.1.0',
  apiBaseUrl: 'http://localhost:8000/api/v1',
  wsBaseUrl: 'ws://localhost:8000/ws',
  debug: true,
  httpTimeoutMs: 30000,
};
