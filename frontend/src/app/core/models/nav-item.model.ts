/**
 * One entry in the sidebar navigation menu. Supports nesting (a group
 * with `children` renders as an expandable section, never navigates
 * itself). `permission` is unused today — reserved so a future
 * permission-aware menu doesn't need a shape change, only a filter step.
 */
export interface NavItem {
  id: string;
  label: string;
  icon?: string;
  route?: string;
  children?: NavItem[];
  permission?: string;
  badge?: string;
  /** True for an item whose `route` doesn't resolve to a real route yet — NavigationMenuComponent renders it inert (no navigation) instead of a working link. */
  disabled?: boolean;
}
