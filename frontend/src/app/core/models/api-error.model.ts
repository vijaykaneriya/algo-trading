/**
 * Normalized shape every HTTP failure is converted into before it reaches
 * application code — see core/interceptors/error.interceptor.ts. Callers
 * never need to branch on HttpErrorResponse vs. a network error vs. a
 * backend validation payload; they always get this.
 */
export interface ApiError {
  status: number;
  message: string;
  detail?: string;
  path?: string;
  timestamp: string;
  fieldErrors?: Record<string, string[]>;
}
