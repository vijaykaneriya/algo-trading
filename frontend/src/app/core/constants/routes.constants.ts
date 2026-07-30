/**
 * Route path segments, centralized so nothing hardcodes a route string
 * more than once (navigation menu, redirects, breadcrumbs, RouterLink
 * bindings). Feature modules append their own segments here as they're
 * built — empty today on purpose, this step builds no feature routes.
 */
export const APP_ROUTES = {
  root: '',
  dashboard: 'dashboard',
  marketWatch: 'market/watch',
  strategies: 'strategies',
  strategyBuilder: 'strategy-builder',
  decisions: 'decisions',
  risk: 'risk',
  orders: 'orders',
  notFound: '404',
  forbidden: '403',
  login: 'login',
} as const;
