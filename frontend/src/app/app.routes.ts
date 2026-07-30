import type { Routes } from '@angular/router';

import { ShellComponent } from '@layout/shell/shell.component';
import { APP_ROUTES } from '@core/constants/routes.constants';
import { authGuard } from '@core/guards/auth.guard';
import { guestGuard } from '@core/guards/guest.guard';

/**
 * Two top-level branches: the guest-only `/login` route (no shell
 * chrome — see LoginComponent's docstring) and everything else, nested
 * under ShellComponent and gated by `authGuard`. `''` redirects to
 * `/dashboard` (not a component directly) so the dashboard has its own
 * distinct URL/breadcrumb segment — `routerLinkActive` with
 * `exact: false` on the sidebar's Dashboard link would otherwise treat
 * every future route as "active" if the dashboard itself lived at `/`.
 * Frontend Step 4 replaces the Step 1 "foundation ready" placeholder
 * (deleted, not extended, exactly as its own docstring anticipated)
 * with the real Dashboard route. Future feature modules add their own
 * lazy-loaded children array entries here (loadChildren: () =>
 * import(...)) — nothing else about this file's structure needs to
 * change when that happens. A route that additionally needs a specific
 * role/permission adds `canActivate: [roleGuard(...)]` /
 * `[permissionGuard(...)]` alongside (or instead of, since both already
 * check authentication) the inherited authGuard.
 */
export const routes: Routes = [
  {
    path: APP_ROUTES.login,
    canActivate: [guestGuard],
    loadComponent: () => import('@features/auth/login/login.component').then((m) => m.LoginComponent),
  },
  {
    path: APP_ROUTES.root,
    component: ShellComponent,
    canActivate: [authGuard],
    children: [
      {
        path: '',
        pathMatch: 'full',
        redirectTo: APP_ROUTES.dashboard,
      },
      {
        path: APP_ROUTES.dashboard,
        data: { breadcrumb: 'Dashboard', breadcrumbIcon: 'bi-speedometer2' },
        loadComponent: () =>
          import('@features/dashboard/dashboard.component').then((m) => m.DashboardComponent),
      },
      {
        path: APP_ROUTES.marketWatch,
        data: { breadcrumb: 'Market Watch', breadcrumbIcon: 'bi-graph-up' },
        loadComponent: () =>
          import('@features/market-watch/market-watch.component').then((m) => m.MarketWatchComponent),
      },
      {
        path: APP_ROUTES.strategies,
        data: { breadcrumb: 'Strategies', breadcrumbIcon: 'bi-diagram-3' },
        loadComponent: () =>
          import('@features/strategy/strategy.component').then((m) => m.StrategyComponent),
      },
      {
        path: APP_ROUTES.strategyBuilder,
        data: { breadcrumb: 'Strategy Builder', breadcrumbIcon: 'bi-tools' },
        loadComponent: () =>
          import('@features/strategy-builder/strategy-builder.component').then((m) => m.StrategyBuilderComponent),
      },
      {
        path: APP_ROUTES.decisions,
        data: { breadcrumb: 'Decision Center', breadcrumbIcon: 'bi-clipboard-check' },
        loadComponent: () =>
          import('@features/decision-center/decision-center.component').then((m) => m.DecisionCenterComponent),
      },
      {
        path: APP_ROUTES.risk,
        data: { breadcrumb: 'Risk Management Center', breadcrumbIcon: 'bi-shield-check' },
        loadComponent: () =>
          import('@features/risk-center/risk-center.component').then((m) => m.RiskCenterComponent),
      },
      {
        path: APP_ROUTES.orders,
        data: { breadcrumb: 'Order Management Center', breadcrumbIcon: 'bi-receipt' },
        loadComponent: () =>
          import('@features/order-center/order-center.component').then((m) => m.OrderCenterComponent),
      },
      {
        path: APP_ROUTES.forbidden,
        loadComponent: () =>
          import('@layout/forbidden/forbidden.component').then((m) => m.ForbiddenComponent),
      },
      {
        path: APP_ROUTES.notFound,
        loadComponent: () =>
          import('@layout/not-found/not-found.component').then((m) => m.NotFoundComponent),
      },
      {
        path: '**',
        redirectTo: APP_ROUTES.notFound,
      },
    ],
  },
];
