import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { RouterLink } from '@angular/router';
import { BreadcrumbService } from '@core/services/breadcrumb.service';

/**
 * Renders BreadcrumbService's derived trail. Nothing to configure per
 * page beyond setting `data: { breadcrumb, breadcrumbIcon }` on the
 * route — see that service's docstring. Renders nothing (not even an
 * empty nav) when there are 0-1 segments, since a single-level trail
 * ("Home") adds no navigational value.
 */
@Component({
  selector: 'app-breadcrumb',
  standalone: true,
  imports: [RouterLink],
  templateUrl: './breadcrumb.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class BreadcrumbComponent {
  protected readonly breadcrumb = inject(BreadcrumbService);
}
