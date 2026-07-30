import { ChangeDetectionStrategy, Component, input } from '@angular/core';

import { HumanizeEnumPipe } from '@shared/pipes/humanize-enum.pipe';
import { RelativeTimePipe } from '@shared/pipes/relative-time.pipe';
import { StatusIndicatorComponent, type StatusTone } from '@shared/components/status-indicator/status-indicator.component';

/**
 * One row in RecentEventsComponent's list — reuses StatusIndicatorComponent
 * for the severity-colored dot + humanized action label (rather than
 * hand-rolling a second colored-dot element, which would duplicate its
 * encapsulated styles), plus entity/actor/relative-timestamp secondary text.
 */
@Component({
  selector: 'app-event-card',
  standalone: true,
  imports: [HumanizeEnumPipe, RelativeTimePipe, StatusIndicatorComponent],
  templateUrl: './event-card.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class EventCardComponent {
  readonly action = input.required<string>();
  readonly entityType = input<string>();
  readonly actor = input.required<string>();
  readonly timestamp = input.required<string>();
  readonly tone = input<StatusTone>('neutral');
}
