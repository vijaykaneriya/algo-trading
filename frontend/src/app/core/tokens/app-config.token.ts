import { InjectionToken } from '@angular/core';
import type { ApplicationEnvironment } from '@core/models/application-config.model';

/**
 * The raw environment object, DI-injectable. ConfigurationService (which
 * almost everything should depend on instead) wraps this token — inject
 * this directly only if you genuinely need the environment file's exact
 * shape with nothing added.
 */
export const APP_ENVIRONMENT = new InjectionToken<ApplicationEnvironment>('APP_ENVIRONMENT');
