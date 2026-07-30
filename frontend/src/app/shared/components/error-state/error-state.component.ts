import { ChangeDetectionStrategy, Component, input, output, booleanAttribute } from '@angular/core';

import { ButtonComponent } from '@shared/components/button/button.component';

/** Generic "something failed" placeholder with an optional retry action — never shows a stack trace (see GlobalErrorHandler's own rule), just a friendly message the caller supplies. */
@Component({
  selector: 'app-error-state',
  standalone: true,
  imports: [ButtonComponent],
  templateUrl: './error-state.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ErrorStateComponent {
  readonly title = input('Something went wrong');
  readonly message = input('Please try again, or contact support if the problem continues.');
  readonly showRetry = input(true, { transform: booleanAttribute });

  readonly retry = output<void>();
}
