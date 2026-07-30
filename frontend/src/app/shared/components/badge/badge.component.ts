import { ChangeDetectionStrategy, Component, computed, input, booleanAttribute } from '@angular/core';

export type BadgeVariant = 'primary' | 'secondary' | 'success' | 'danger' | 'warning' | 'info' | 'light' | 'dark';

/** Thin wrapper around Bootstrap's `.badge` — variant-driven so nothing hand-writes `bg-{color}` classes ad hoc. */
@Component({
  selector: 'app-badge',
  standalone: true,
  template: `<span class="badge" [class]="badgeClass()"><ng-content /></span>`,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class BadgeComponent {
  readonly variant = input<BadgeVariant>('secondary');
  readonly pill = input(false, { transform: booleanAttribute });

  protected readonly badgeClass = computed(
    () => `text-bg-${this.variant()}${this.pill() ? ' rounded-pill' : ''}`,
  );
}
