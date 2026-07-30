import { ChangeDetectionStrategy, Component, booleanAttribute, input } from '@angular/core';

import { LoadingSpinnerComponent } from '@shared/components/loading-spinner/loading-spinner.component';

/**
 * Consistent outer wrapper every routed feature page uses — fluid
 * Bootstrap container, standard vertical rhythm, and (Frontend Step 2)
 * optional title/subtitle/actions row + toolbar slot + loading
 * placeholder, so a feature page composes exactly one component instead
 * of PageHeaderComponent + a manual loading check every time.
 *
 * Deliberately does NOT compose PageHeaderComponent internally: Angular
 * content projection only flows one level — content passed to this
 * component (e.g. a `[page-header-actions]` button) has already been
 * consumed once it lands in this component's own `<ng-content>`, and a
 * *nested* `<app-page-header><ng-content select="[page-header-actions]" /></app-page-header>`
 * cannot re-select it into PageHeaderComponent's own slot (verified
 * empirically — the projected content silently disappears, it doesn't
 * error). The title/subtitle/actions markup below is intentionally the
 * same handful of lines as PageHeaderComponent's own template — the
 * alternative (a TemplateRef/ngTemplateOutlet-based rewrite of
 * PageHeaderComponent) is more machinery than this step's placeholder
 * scope justifies; a page that needs PageHeaderComponent's exact
 * component identity still uses it directly instead of `title`/`subtitle` here.
 */
@Component({
  selector: 'app-page-container',
  standalone: true,
  imports: [LoadingSpinnerComponent],
  templateUrl: './page-container.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class PageContainerComponent {
  readonly fluid = input(true, { transform: booleanAttribute });
  readonly title = input<string>();
  readonly subtitle = input<string>();
  readonly loading = input(false, { transform: booleanAttribute });
  readonly loadingLabel = input('Loading…');
}
