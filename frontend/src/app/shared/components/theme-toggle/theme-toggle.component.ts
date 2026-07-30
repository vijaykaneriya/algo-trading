import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { ThemeService } from '@core/services/theme.service';

/**
 * Header-region theme control — cycles light -> dark -> auto -> light.
 * Reads/writes ThemeService directly (the one place theme state lives);
 * has no state of its own.
 */
@Component({
  selector: 'app-theme-toggle',
  standalone: true,
  templateUrl: './theme-toggle.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ThemeToggleComponent {
  protected readonly theme = inject(ThemeService);

  protected cycle(): void {
    const order = ['light', 'dark', 'auto'] as const;
    const next = order[(order.indexOf(this.theme.mode()) + 1) % order.length];
    this.theme.setMode(next);
  }

  protected iconFor(mode: string): string {
    if (mode === 'light') return 'bi-sun';
    if (mode === 'dark') return 'bi-moon-stars';
    return 'bi-circle-half';
  }
}
