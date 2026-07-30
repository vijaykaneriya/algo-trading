import type { AfterViewInit, ElementRef, OnDestroy } from '@angular/core';
import { ChangeDetectionStrategy, Component, effect, inject, input, viewChild } from '@angular/core';
import type { ECharts, EChartsOption } from 'echarts';

import { ThemeService } from '@core/services/theme.service';
import { LoggerService } from '@core/services/logger.service';

/**
 * Thin ECharts wrapper — the one place `echarts` is imported anywhere in
 * this app. Lazy-loaded (`import('echarts')` inside ngAfterViewInit, not
 * a top-level import) so a page that never renders a chart never pays
 * for the ~1MB library, matching this codebase's established
 * `provideAnimationsAsync()`-style "pay only if you use it" convention.
 *
 * Re-initializes the chart instance on a THEME change (ECharts has no
 * live theme-swap API — the documented way is dispose + re-init) but
 * only calls `setOption()` on the existing instance for an OPTION
 * change (e.g. every dashboard refresh), so a 30-second auto-refresh
 * doesn't throw away and rebuild the whole chart each time.
 */
@Component({
  selector: 'app-echart',
  standalone: true,
  template: `<div #host class="echart-host" [style.height]="height()" role="img" [attr.aria-label]="ariaLabel()"></div>`,
  // Host defaults to `display: inline`, which gives the custom element
  // (and so its child div) no real width to measure — the same issue
  // HeaderComponent/SidebarComponent/FooterComponent hit in Frontend
  // Step 2. `block` (not `contents`, since this component's own root
  // div needs `style.height` to actually apply to a real box) is what
  // makes echarts' own `clientWidth`/`clientHeight` reads non-zero.
  styles: [':host { display: block; }'],
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class EChartComponent implements AfterViewInit, OnDestroy {
  private readonly hostRef = viewChild.required<ElementRef<HTMLDivElement>>('host');
  private readonly themeService = inject(ThemeService);
  private readonly logger = inject(LoggerService);

  readonly option = input.required<EChartsOption>();
  readonly height = input('16rem');
  readonly ariaLabel = input('Chart');

  private chart: ECharts | null = null;
  private resizeObserver: ResizeObserver | null = null;
  private viewReady = false;

  constructor() {
    effect(() => {
      const opt = this.option();
      this.chart?.setOption(opt, true);
    });

    effect(() => {
      const theme = this.themeService.resolvedTheme();
      if (this.viewReady) {
        void this.initChart(theme);
      }
    });
  }

  async ngAfterViewInit(): Promise<void> {
    this.viewReady = true;
    await this.initChart(this.themeService.resolvedTheme());
    this.resizeObserver = new ResizeObserver(() => this.chart?.resize());
    this.resizeObserver.observe(this.hostRef().nativeElement);
  }

  ngOnDestroy(): void {
    this.resizeObserver?.disconnect();
    this.chart?.dispose();
  }

  private async initChart(theme: 'light' | 'dark'): Promise<void> {
    try {
      const echarts = await import('echarts');
      this.chart?.dispose();
      this.chart = echarts.init(this.hostRef().nativeElement, theme === 'dark' ? 'dark' : undefined);
      this.chart.setOption(this.option());
    } catch (error) {
      this.logger.warn('EChartComponent: failed to load/initialize echarts', error);
    }
  }
}
