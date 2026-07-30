import type {
  ApplicationConfig} from '@angular/core';
import {
  ErrorHandler,
  provideAppInitializer,
  provideBrowserGlobalErrorListeners,
  provideZoneChangeDetection,
  inject,
} from '@angular/core';
import { provideRouter, withComponentInputBinding, withViewTransitions } from '@angular/router';
import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { provideAnimationsAsync } from '@angular/platform-browser/animations/async';
import { firstValueFrom } from 'rxjs';

import { routes } from './app.routes';
import { environment } from '@env/environment';
import { APP_ENVIRONMENT } from '@core/tokens/app-config.token';
import { GlobalErrorHandler } from '@core/config/global-error-handler';
import { baseUrlInterceptor } from '@core/interceptors/base-url.interceptor';
import { correlationIdInterceptor } from '@core/interceptors/correlation-id.interceptor';
import { authTokenInterceptor } from '@core/interceptors/auth-token.interceptor';
import { loggingInterceptor } from '@core/interceptors/logging.interceptor';
import { loadingInterceptor } from '@core/interceptors/loading.interceptor';
import { timeoutInterceptor } from '@core/interceptors/timeout.interceptor';
import { errorInterceptor } from '@core/interceptors/error.interceptor';
import { AuthService } from '@core/auth/auth.service';

export const appConfig: ApplicationConfig = {
  providers: [
    provideBrowserGlobalErrorListeners(),
    provideZoneChangeDetection({ eventCoalescing: true }),
    provideRouter(routes, withComponentInputBinding(), withViewTransitions()),
    // Loaded async (its own lazy chunk) so pages that trigger no
    // animation never pay for the animations engine — only components
    // that actually declare a trigger() (e.g. ToastHostComponent) do.
    provideAnimationsAsync(),
    // Order matters. Angular's functional interceptors nest like
    // middleware: the FIRST interceptor in this array is OUTERMOST (its
    // `next()` call wraps everything after it), the LAST is innermost
    // (closest to the actual HTTP call). An interceptor's catchError can
    // only see errors thrown by interceptors positioned AFTER it — errors
    // thrown by anything BEFORE it in the array never reach it.
    //
    // errorInterceptor must therefore come before timeoutInterceptor, not
    // after — verified with a real RxJS timeout()+catchError() chain: with
    // error placed last (the seemingly obvious "catch everything at the
    // end" ordering), a TimeoutError escapes it uncaught every time,
    // because timeout()'s own operator throws from OUTSIDE where
    // errorInterceptor's catchError is attached. Base URL resolves first
    // (everything downstream needs the final URL), then correlation id /
    // logging, then error (now wrapping loading+timeout+backend, so it
    // catches both timeouts and backend failures), then loading
    // (brackets timeout+backend), then timeout closest to the actual call.
    provideHttpClient(
      withInterceptors([
        baseUrlInterceptor,
        correlationIdInterceptor,
        // Header attachment only — doesn't throw, so its position
        // relative to errorInterceptor doesn't affect catchError
        // visibility the way timeout's does. Placed before logging so a
        // logged request already shows whether it carried a token.
        authTokenInterceptor,
        loggingInterceptor,
        errorInterceptor,
        loadingInterceptor,
        timeoutInterceptor,
      ]),
    ),
    { provide: APP_ENVIRONMENT, useValue: environment },
    { provide: ErrorHandler, useClass: GlobalErrorHandler },
    // Resolves any persisted session BEFORE the router runs its first
    // navigation — see SessionService.restore()'s docstring for why
    // guards must never see the 'restoring' status. firstValueFrom
    // (not a raw subscribe) is what makes bootstrap actually wait.
    provideAppInitializer(() => firstValueFrom(inject(AuthService).restoreSession())),
  ],
};
