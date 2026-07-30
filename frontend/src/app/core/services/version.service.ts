import { Injectable, inject } from '@angular/core';
import { ConfigurationService } from '@core/services/configuration.service';

/** Exposes the running app's version/name for footer/header display — a thin, deliberately trivial read of ConfigurationService. */
@Injectable({ providedIn: 'root' })
export class VersionService {
  private readonly config = inject(ConfigurationService);

  get version(): string {
    return this.config.appVersion;
  }

  get name(): string {
    return this.config.appName;
  }

  get environmentLabel(): string {
    return this.config.isProduction ? 'Production' : 'Development';
  }
}
