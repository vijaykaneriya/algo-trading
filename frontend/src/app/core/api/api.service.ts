import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import type { Observable } from 'rxjs';

export type ApiQueryParams = Record<string, string | number | boolean | undefined | null>;

function buildParams(query?: ApiQueryParams): HttpParams {
  let params = new HttpParams();
  if (!query) {
    return params;
  }
  for (const [key, value] of Object.entries(query)) {
    if (value !== undefined && value !== null) {
      params = params.set(key, String(value));
    }
  }
  return params;
}

/**
 * The one HTTP entry point application/feature code should use — nothing
 * outside this service should inject HttpClient directly. Every method
 * takes a path RELATIVE to the API base (e.g. 'trade/open', never a full
 * URL) — base-url.interceptor.ts resolves that against
 * ConfigurationService.apiBaseUrl, so this service doesn't need to know
 * it. Timeout, logging, loading indicator, and error normalization are
 * likewise all handled centrally by the interceptor chain (see
 * core/interceptors), not repeated here.
 *
 * Deliberately generic — no endpoint knowledge, no business logic. This
 * step wires the layer only; feature services (a later step) call these
 * methods with their own paths/types.
 */
@Injectable({ providedIn: 'root' })
export class ApiService {
  private readonly http = inject(HttpClient);

  get<T>(path: string, query?: ApiQueryParams): Observable<T> {
    return this.http.get<T>(path, { params: buildParams(query) });
  }

  post<T>(path: string, body: unknown, query?: ApiQueryParams): Observable<T> {
    return this.http.post<T>(path, body, { params: buildParams(query) });
  }

  put<T>(path: string, body: unknown, query?: ApiQueryParams): Observable<T> {
    return this.http.put<T>(path, body, { params: buildParams(query) });
  }

  patch<T>(path: string, body: unknown, query?: ApiQueryParams): Observable<T> {
    return this.http.patch<T>(path, body, { params: buildParams(query) });
  }

  delete<T>(path: string, query?: ApiQueryParams): Observable<T> {
    return this.http.delete<T>(path, { params: buildParams(query) });
  }
}
