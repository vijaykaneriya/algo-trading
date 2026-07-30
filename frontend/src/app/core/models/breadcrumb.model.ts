/**
 * One breadcrumb segment. BreadcrumbService derives these from
 * ActivatedRoute's data (`route.data.breadcrumb`) by default —
 * `route.data.breadcrumbIcon` sets `icon` — so most routes need no code,
 * just a data property. See layout/breadcrumb.
 */
export interface BreadcrumbSegment {
  label: string;
  url: string;
  icon?: string;
}
