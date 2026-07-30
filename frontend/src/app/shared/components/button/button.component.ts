import { ChangeDetectionStrategy, Component, computed, input, output, booleanAttribute } from '@angular/core';

export type ButtonVariant =
  | 'primary'
  | 'secondary'
  | 'success'
  | 'danger'
  | 'warning'
  | 'info'
  | 'light'
  | 'dark'
  | 'outline-primary'
  | 'outline-secondary'
  | 'link';

export type ButtonSize = 'sm' | 'md' | 'lg';

/**
 * Bootstrap-styled button with a built-in loading state (shows a spinner,
 * disables itself, does NOT emit `clicked` while loading — callers never
 * need to guard against a double-submit themselves).
 */
@Component({
  selector: 'app-button',
  standalone: true,
  templateUrl: './button.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ButtonComponent {
  readonly variant = input<ButtonVariant>('primary');
  readonly size = input<ButtonSize>('md');
  readonly type = input<'button' | 'submit' | 'reset'>('button');
  readonly disabled = input(false, { transform: booleanAttribute });
  readonly loading = input(false, { transform: booleanAttribute });
  readonly fullWidth = input(false, { transform: booleanAttribute });

  readonly clicked = output<MouseEvent>();

  /** Bootstrap only defines .btn-sm/.btn-lg — 'md' (default) intentionally adds no size class. */
  protected readonly sizeClass = computed(() => (this.size() === 'md' ? '' : `btn-${this.size()}`));

  protected onClick(event: MouseEvent): void {
    if (this.disabled() || this.loading()) {
      return;
    }
    this.clicked.emit(event);
  }
}
