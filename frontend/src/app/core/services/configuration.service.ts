import { Injectable, inject } from '@angular/core';
import { APP_ENVIRONMENT } from '@core/tokens/app-config.token';
import type { ApplicationConfiguration } from '@core/models/application-config.model';

/**
 * The one place application code reads build/runtime configuration from —
 * nothing else should import `environment` directly (the app.config.ts
 * providers wiring is the only exception, since it's what populates the
 * APP_ENVIRONMENT token this service reads).
 */
@Injectable({ providedIn: 'root' })
export class ConfigurationService {
  private readonly environment = inject(APP_ENVIRONMENT);

  private readonly configuration: ApplicationConfiguration = {
    ...this.environment,
  };

  get config(): ApplicationConfiguration {
    return this.configuration;
  }

  get apiBaseUrl(): string {
    return this.configuration.apiBaseUrl;
  }

  get wsBaseUrl(): string {
    return this.configuration.wsBaseUrl;
  }

  get isProduction(): boolean {
    return this.configuration.production;
  }

  get isDebug(): boolean {
    return this.configuration.debug;
  }

  get appName(): string {
    return this.configuration.appName;
  }

  get appVersion(): string {
    return this.configuration.appVersion;
  }

  get httpTimeoutMs(): number {
    return this.configuration.httpTimeoutMs;
  }
}
