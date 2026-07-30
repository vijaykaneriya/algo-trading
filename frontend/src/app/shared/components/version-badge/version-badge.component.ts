import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { VersionService } from '@core/services/version.service';

/** Small "v{version}" label — footer/header display, no interaction. */
@Component({
  selector: 'app-version-badge',
  standalone: true,
  template: `<span class="version-badge text-body-secondary small">v{{ version.version }}</span>`,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class VersionBadgeComponent {
  protected readonly version = inject(VersionService);
}
