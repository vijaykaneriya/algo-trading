import { ChangeDetectionStrategy, Component, input } from '@angular/core';

/**
 * Standard page title row every feature page composes at the top of its
 * own template — title, optional subtitle, and an `[page-header-actions]`
 * projection slot for page-level buttons (e.g. "New Order"), kept
 * separate from the app shell's own header (layout/header), which is
 * app-wide chrome, not per-page.
 */
@Component({
  selector: 'app-page-header',
  standalone: true,
  templateUrl: './page-header.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class PageHeaderComponent {
  readonly title = input.required<string>();
  readonly subtitle = input<string>();
}
