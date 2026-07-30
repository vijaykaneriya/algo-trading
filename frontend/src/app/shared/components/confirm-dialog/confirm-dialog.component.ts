import { ChangeDetectionStrategy, Component, input, output, booleanAttribute } from '@angular/core';

import { ButtonComponent } from '@shared/components/button/button.component';

/**
 * Placeholder confirmation dialog — functional (renders/hides via
 * `visible`, emits confirmed()/cancelled()), but deliberately simple:
 * driven entirely by inputs/outputs from the caller, no dialog *service*
 * with dynamic component creation yet (no feature needs "confirm from
 * anywhere" today). Uses Bootstrap's modal markup/classes directly
 * rather than its JS bundle, so it works with signal-driven visibility
 * alone — no ng-bootstrap or bootstrap.bundle.js dependency introduced.
 */
@Component({
  selector: 'app-confirm-dialog',
  standalone: true,
  imports: [ButtonComponent],
  templateUrl: './confirm-dialog.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ConfirmDialogComponent {
  readonly visible = input(false, { transform: booleanAttribute });
  readonly title = input('Are you sure?');
  readonly message = input('This action cannot be undone.');
  readonly confirmText = input('Confirm');
  readonly cancelText = input('Cancel');
  readonly danger = input(false, { transform: booleanAttribute });

  readonly confirmed = output<void>();
  readonly cancelled = output<void>();
}
