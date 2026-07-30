import { Injectable, signal } from '@angular/core';
import type { NavItem } from '@core/models/nav-item.model';

/**
 * Placeholder menu — illustrates the intended information architecture
 * (matching Step 2's "do not implement business navigation yet" rule:
 * every leaf is `disabled: true`, so NavigationMenuComponent renders it
 * inert — no `routerLink`, no navigation — rather than a working link
 * to a route that doesn't exist). A future feature module calls
 * `registerMany()` with its own enabled NavItem to get a working link,
 * with zero changes to NavigationMenuComponent itself. `dashboard` is
 * the first entry flipped to a real link (Frontend Step 4) — exactly
 * the one-line `disabled: false` change this comment always anticipated.
 */
const PLACEHOLDER_MENU: NavItem[] = [
  { id: 'dashboard', label: 'Dashboard', icon: 'bi-speedometer2', route: '/dashboard' },
  {
    id: 'market',
    label: 'Market',
    icon: 'bi-graph-up',
    children: [
      { id: 'market-watch', label: 'Market Watch', route: '/market/watch' },
      { id: 'market-scanner', label: 'Scanner', route: '/market/scanner', disabled: true },
    ],
  },
  { id: 'strategies', label: 'Strategies', icon: 'bi-diagram-3', route: '/strategies' },
  { id: 'strategy-builder', label: 'Strategy Builder', icon: 'bi-tools', route: '/strategy-builder' },
  { id: 'decisions', label: 'Decision Center', icon: 'bi-clipboard-check', route: '/decisions' },
  { id: 'risk', label: 'Risk', icon: 'bi-shield-check', route: '/risk' },
  {
    id: 'trading',
    label: 'Trading',
    icon: 'bi-arrow-left-right',
    children: [
      { id: 'orders', label: 'Orders', route: '/orders' },
      { id: 'trades', label: 'Trades', route: '/trades', disabled: true },
      { id: 'portfolio', label: 'Portfolio', route: '/portfolio', disabled: true },
    ],
  },
  { id: 'reports', label: 'Reports', icon: 'bi-file-earmark-bar-graph', route: '/reports', disabled: true },
];

/**
 * Exposes the sidebar's menu tree as a signal — a real feature module
 * would call `register()`/`registerMany()` to add its own NavItems
 * instead of this list being hardcoded; kept as a plain signal (not a
 * computed merge of per-feature registrations) since this step has
 * nothing to merge yet.
 */
@Injectable({ providedIn: 'root' })
export class NavigationMenuService {
  private readonly items = signal<NavItem[]>(PLACEHOLDER_MENU);

  readonly menu = this.items.asReadonly();

  registerMany(newItems: NavItem[]): void {
    this.items.update((current) => [...current, ...newItems]);
  }
}
