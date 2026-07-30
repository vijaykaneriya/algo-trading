import { ChangeDetectionStrategy, Component, inject } from '@angular/core';

import { EmptyStateComponent } from '@shared/components/empty-state/empty-state.component';
import { ButtonComponent } from '@shared/components/button/button.component';
import { NavigationService } from '@core/services/navigation.service';
import { APP_ROUTES } from '@core/constants/routes.constants';

/** Wildcard route target — see app.routes.ts. */
@Component({
  selector: 'app-not-found',
  standalone: true,
  imports: [EmptyStateComponent, ButtonComponent],
  templateUrl: './not-found.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class NotFoundComponent {
  private readonly navigation = inject(NavigationService);
  protected readonly homePath = `/${APP_ROUTES.root}`;

  protected goHome(): void {
    this.navigation.navigateTo(this.homePath);
  }
}
