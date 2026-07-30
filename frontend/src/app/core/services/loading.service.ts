import { Injectable, computed, signal } from '@angular/core';

/**
 * Global "is anything loading" state, backed by a counter (not a bool) so
 * concurrent requests don't clobber each other — e.g. two HTTP calls in
 * flight, the first finishes: isLoading must stay true until the second
 * finishes too. The loading interceptor is this service's only expected
 * caller for start()/stop(); components should only ever read
 * isLoading().
 */
@Injectable({ providedIn: 'root' })
export class LoadingService {
  private readonly activeRequests = signal(0);

  readonly isLoading = computed(() => this.activeRequests() > 0);

  start(): void {
    this.activeRequests.update((count) => count + 1);
  }

  stop(): void {
    this.activeRequests.update((count) => Math.max(0, count - 1));
  }
}
