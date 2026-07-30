import { ChangeDetectionStrategy, Component, inject } from '@angular/core';

import { VersionService } from '@core/services/version.service';
import { ConfigurationService } from '@core/services/configuration.service';
import { StatusIndicatorComponent } from '@shared/components/status-indicator/status-indicator.component';

/**
 * App shell's footer — version/environment display only, no business
 * content. Build date and connection status are both genuine
 * placeholders (Frontend Step 2's explicit scope: "no API integrations
 * yet") — `buildTimestamp` shows once a real build step sets it
 * (`ApplicationConfiguration.buildTimestamp`, currently unset in both
 * environment files); connection status shows 'Not connected' rather
 * than omitting the indicator, so the UI slot a future backend
 * integration fills in already exists.
 */
@Component({
  selector: 'app-footer',
  standalone: true,
  imports: [StatusIndicatorComponent],
  templateUrl: './footer.component.html',
  // See header.component.ts's identical comment.
  styles: [':host { display: contents; }'],
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class FooterComponent {
  protected readonly version = inject(VersionService);
  protected readonly config = inject(ConfigurationService);
  protected readonly currentYear = new Date().getFullYear();
}
