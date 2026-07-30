import { ChangeDetectionStrategy, Component, booleanAttribute, effect, inject, input, output } from '@angular/core';
import { NonNullableFormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';

import { ButtonComponent } from '@shared/components/button/button.component';

export interface CreateStrategyFormValue {
  name: string;
  description: string;
  category: string;
}

/** Clones `ConfirmDialogComponent`'s raw-Bootstrap-modal pattern with form fields in the body instead of a static message — same reasoning as `OrderDetailDialogComponent`'s own clone: no ng-bootstrap dependency needed for a signal-driven modal. */
@Component({
  selector: 'app-create-strategy-dialog',
  standalone: true,
  imports: [ReactiveFormsModule, ButtonComponent],
  templateUrl: './create-strategy-dialog.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class CreateStrategyDialogComponent {
  readonly visible = input(false, { transform: booleanAttribute });
  readonly submitting = input(false, { transform: booleanAttribute });

  readonly created = output<CreateStrategyFormValue>();
  readonly cancelled = output<void>();

  private readonly fb = inject(NonNullableFormBuilder);

  protected readonly form = this.fb.group({
    name: this.fb.control('', { validators: [Validators.required, Validators.pattern(/^[A-Za-z0-9_-]+$/)] }),
    description: this.fb.control(''),
    category: this.fb.control('general', { validators: [Validators.required] }),
  });

  constructor() {
    effect(() => {
      if (!this.visible()) this.form.reset({ name: '', description: '', category: 'general' });
    });
  }

  protected onSubmit(): void {
    if (this.form.invalid) return;
    this.created.emit(this.form.getRawValue());
  }
}
