import { ChangeDetectionStrategy, Component } from '@angular/core';

import { EmptyStateComponent } from '@shared/components/empty-state/empty-state.component';

/** No decision-specific logs endpoint exists anywhere in the backend — static, no API call attempted. */
@Component({
  selector: 'app-logs-tab',
  standalone: true,
  imports: [EmptyStateComponent],
  template: `<app-empty-state
    icon="bi-slash-circle"
    title="Not available"
    message="No decision-specific logs endpoint exists in the backend today."
  />`,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class LogsTabComponent {}
