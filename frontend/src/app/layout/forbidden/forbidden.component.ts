import { ChangeDetectionStrategy, Component, inject } from '@angular/core';

import { EmptyStateComponent } from '@shared/components/empty-state/empty-state.component';
import { ButtonComponent } from '@shared/components/button/button.component';
import { NavigationService } from '@core/services/navigation.service';
import { APP_ROUTES } from '@core/constants/routes.constants';

/** roleGuard/permissionGuard's redirect target for an authenticated user who lacks the required role/permission — see core/guards. */
@Component({
  selector: 'app-forbidden',
  standalone: true,
  imports: [EmptyStateComponent, ButtonComponent],
  templateUrl: './forbidden.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ForbiddenComponent {
  private readonly navigation = inject(NavigationService);
  protected readonly homePath = `/${APP_ROUTES.root}`;

  protected goHome(): void {
    this.navigation.navigateTo(this.homePath);
  }
}
