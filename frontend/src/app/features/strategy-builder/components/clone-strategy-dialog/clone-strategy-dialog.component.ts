import { ChangeDetectionStrategy, Component, booleanAttribute, effect, inject, input, output } from '@angular/core';
import { NonNullableFormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';

import { ButtonComponent } from '@shared/components/button/button.component';

@Component({
  selector: 'app-clone-strategy-dialog',
  standalone: true,
  imports: [ReactiveFormsModule, ButtonComponent],
  templateUrl: './clone-strategy-dialog.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class CloneStrategyDialogComponent {
  readonly visible = input(false, { transform: booleanAttribute });
  readonly sourceName = input<string | null>(null);
  readonly submitting = input(false, { transform: booleanAttribute });

  readonly cloned = output<string>();
  readonly cancelled = output<void>();

  private readonly fb = inject(NonNullableFormBuilder);

  protected readonly form = this.fb.group({
    newName: this.fb.control('', { validators: [Validators.required, Validators.pattern(/^[A-Za-z0-9_-]+$/)] }),
  });

  constructor() {
    effect(() => {
      if (!this.visible()) this.form.reset({ newName: '' });
    });
  }

  protected onSubmit(): void {
    if (this.form.invalid) return;
    this.cloned.emit(this.form.getRawValue().newName);
  }
}
