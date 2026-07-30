import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { ConfigurationService } from '@core/services/configuration.service';
import { BadgeComponent } from '@shared/components/badge/badge.component';

/** Small header-region indicator so it's always obvious which environment is being viewed — hidden in production (no badge needed once it's the only environment users see). */
@Component({
  selector: 'app-environment-badge',
  standalone: true,
  imports: [BadgeComponent],
  templateUrl: './environment-badge.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class EnvironmentBadgeComponent {
  protected readonly config = inject(ConfigurationService);
}
