import { ChangeDetectionStrategy, Component, input, booleanAttribute } from '@angular/core';

export type SpinnerSize = 'sm' | 'md' | 'lg';

/** Bootstrap spinner, optionally centered with a label — the one loading indicator every feature should reuse instead of hand-rolling one. */
@Component({
  selector: 'app-loading-spinner',
  standalone: true,
  templateUrl: './loading-spinner.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class LoadingSpinnerComponent {
  readonly size = input<SpinnerSize>('md');
  readonly label = input('Loading…');
  readonly centered = input(true, { transform: booleanAttribute });
}
