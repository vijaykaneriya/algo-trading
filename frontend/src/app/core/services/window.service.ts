import type { OnDestroy } from '@angular/core';
import { Injectable, inject, signal } from '@angular/core';
import { WINDOW } from '@core/tokens/window.token';
import { LAYOUT_BREAKPOINTS } from '@core/constants/layout.constants';
import { LoggerService } from '@core/services/logger.service';

export type LayoutMode = 'mobile' | 'tablet' | 'laptop' | 'desktop';

function resolveLayoutMode(width: number): LayoutMode {
  if (width < LAYOUT_BREAKPOINTS.md) return 'mobile';
  if (width < LAYOUT_BREAKPOINTS.lg) return 'tablet';
  if (width < LAYOUT_BREAKPOINTS.xxl) return 'laptop';
  return 'desktop';
}

/**
 * Signal-based window size / responsive layout mode, updated on resize.
 * Every layout component reads `layoutMode`/`isMobile` from here instead
 * of registering its own resize listener.
 */
@Injectable({ providedIn: 'root' })
export class WindowService implements OnDestroy {
  private readonly window = inject(WINDOW);
  private readonly logger = inject(LoggerService);

  readonly width = signal(this.window.innerWidth);
  readonly height = signal(this.window.innerHeight);
  readonly layoutMode = signal<LayoutMode>(resolveLayoutMode(this.window.innerWidth));
  readonly isMobile = signal(resolveLayoutMode(this.window.innerWidth) === 'mobile');

  private readonly resizeListener = (): void => this.onResize();

  constructor() {
    this.window.addEventListener('resize', this.resizeListener);
  }

  ngOnDestroy(): void {
    this.window.removeEventListener('resize', this.resizeListener);
  }

  private onResize(): void {
    const width = this.window.innerWidth;
    const height = this.window.innerHeight;
    this.width.set(width);
    this.height.set(height);
    const mode = resolveLayoutMode(width);
    // Logged only on an actual layout-mode change, not every pixel of a
    // resize drag — "log layout events... avoid excessive logging."
    if (mode !== this.layoutMode()) {
      this.logger.info(`WindowService: layout mode changed to '${mode}' (${width}x${height})`);
    }
    this.layoutMode.set(mode);
    this.isMobile.set(mode === 'mobile');
  }
}
