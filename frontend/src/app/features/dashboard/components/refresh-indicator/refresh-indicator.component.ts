import { ChangeDetectionStrategy, Component, booleanAttribute, input } from '@angular/core';

import { RelativeTimePipe } from '@shared/pipes/relative-time.pipe';

/** "Updated 2m ago" text + a small spinner while a refresh is in flight — the one place that formatting lives, instead of every toolbar re-deriving it. */
@Component({
  selector: 'app-refresh-indicator',
  standalone: true,
  imports: [RelativeTimePipe],
  templateUrl: './refresh-indicator.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class RefreshIndicatorComponent {
  readonly loading = input(false, { transform: booleanAttribute });
  readonly lastRefreshedAt = input<Date | null>(null);
}
