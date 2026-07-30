import { Injectable, inject } from '@angular/core';
import { ConfigurationService } from '@core/services/configuration.service';

export type LogLevel = 'debug' | 'info' | 'warn' | 'error';

/**
 * The only place `console.*` should be called from in this app (see
 * eslint.config.js's `no-console` rule — 'warn'/'error' are allowed
 * through it directly since they're also legitimate framework-level
 * escape hatches, but application code should still prefer this
 * service so log level is centrally configurable).
 *
 * debug()/info() are silenced when ConfigurationService.isDebug is
 * false (i.e. production, unless explicitly overridden) — warn()/error()
 * always print, since those indicate something a production user's
 * session actually hit.
 */
@Injectable({ providedIn: 'root' })
export class LoggerService {
  private readonly config = inject(ConfigurationService);

  debug(message: string, ...args: unknown[]): void {
    if (!this.config.isDebug) {
      return;
    }
    // eslint-disable-next-line no-console -- this service is the one sanctioned place for console.* (see class docstring)
    console.debug(this.prefix('debug'), message, ...args);
  }

  info(message: string, ...args: unknown[]): void {
    if (!this.config.isDebug) {
      return;
    }
    // eslint-disable-next-line no-console -- this service is the one sanctioned place for console.* (see class docstring)
    console.info(this.prefix('info'), message, ...args);
  }

  warn(message: string, ...args: unknown[]): void {
    console.warn(this.prefix('warn'), message, ...args);
  }

  error(message: string, ...args: unknown[]): void {
    console.error(this.prefix('error'), message, ...args);
  }

  private prefix(level: LogLevel): string {
    return `[${new Date().toISOString()}] [${level.toUpperCase()}]`;
  }
}
