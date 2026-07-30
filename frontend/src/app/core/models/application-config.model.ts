/**
 * The full shape of `environment.ts` / `environment.production.ts`.
 * Both files must stay structurally identical to this interface — the
 * build swaps one for the other via angular.json's fileReplacements,
 * never both at once.
 */
export interface ApplicationEnvironment {
  readonly production: boolean;
  readonly appName: string;
  readonly appVersion: string;
  readonly apiBaseUrl: string;
  readonly wsBaseUrl: string;
  readonly debug: boolean;
  readonly httpTimeoutMs: number;
}

/**
 * Runtime application configuration — a superset of the build-time
 * environment, assembled by ConfigurationService. Kept as a distinct
 * type from ApplicationEnvironment because future steps may extend this
 * with values that only become known at runtime (e.g. feature flags
 * fetched from the backend), without having to touch environment files.
 */
export interface ApplicationConfiguration extends ApplicationEnvironment {
  readonly buildTimestamp?: string;
}
