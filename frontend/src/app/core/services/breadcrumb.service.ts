import { Injectable, inject } from '@angular/core';
import type { ActivatedRouteSnapshot} from '@angular/router';
import { NavigationEnd, Router } from '@angular/router';
import { filter, map, startWith } from 'rxjs';
import { toSignal } from '@angular/core/rxjs-interop';
import type { BreadcrumbSegment } from '@core/models/breadcrumb.model';

function buildUrl(segments: ActivatedRouteSnapshot[], index: number): string {
  return (
    '/' +
    segments
      .slice(0, index + 1)
      .map((s) => s.url.map((u) => u.path).join('/'))
      .filter(Boolean)
      .join('/')
  );
}

function flatten(root: ActivatedRouteSnapshot): ActivatedRouteSnapshot[] {
  const chain: ActivatedRouteSnapshot[] = [];
  let current: ActivatedRouteSnapshot | null = root;
  while (current) {
    chain.push(current);
    current = current.firstChild;
  }
  return chain;
}

/**
 * Derives breadcrumb segments purely from route data — a route opts in
 * with `data: { breadcrumb: 'Orders', breadcrumbIcon: 'bi-list-check' }`
 * (see routes.constants.ts usage in a later feature step); routes
 * without a `breadcrumb` data entry are skipped rather than falling back
 * to the raw URL segment, so an intermediate layout route contributes
 * nothing to the trail.
 */
@Injectable({ providedIn: 'root' })
export class BreadcrumbService {
  private readonly router = inject(Router);

  readonly segments = toSignal(
    this.router.events.pipe(
      filter((event): event is NavigationEnd => event instanceof NavigationEnd),
      startWith(null),
      map(() => this.build()),
    ),
    { initialValue: [] as BreadcrumbSegment[] },
  );

  private build(): BreadcrumbSegment[] {
    const chain = flatten(this.router.routerState.snapshot.root);
    const result: BreadcrumbSegment[] = [];

    chain.forEach((snapshot, index) => {
      const label = snapshot.data['breadcrumb'] as string | undefined;
      if (!label) {
        return;
      }
      const url = buildUrl(chain, index);
      const previous = result[result.length - 1];
      // Angular's router inherits a parent route's `data` onto an
      // empty-path child by default (paramsInheritanceStrategy:
      // 'emptyOnly') — a very common "index route" shape
      // (`{ path: 'orders', data: {...}, children: [{ path: '', component }] }`)
      // would otherwise produce two identical consecutive segments for
      // what a user perceives as one navigational step. Confirmed with
      // a real router navigation, not assumed.
      if (previous && previous.label === label && previous.url === url) {
        return;
      }
      result.push({ label, url, icon: snapshot.data['breadcrumbIcon'] as string | undefined });
    });

    return result;
  }
}
