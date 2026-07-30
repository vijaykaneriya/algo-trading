import { TestBed } from '@angular/core/testing';
import type { EChartsOption } from 'echarts';
import { EChartComponent } from '@features/dashboard/components/echart/echart.component';
import { provideTestAppEnvironment } from '@core/testing/app-environment.testing';

/**
 * echarts is real (not mocked) here — it lazy-loads via a genuine
 * `import('echarts')` and renders into the DOM via canvas/SVG, which
 * headless Chrome supports natively (unlike jsdom). These are smoke
 * tests for the wrapper's lifecycle, not pixel-level chart assertions —
 * PnlTrendChartComponent etc. test the pure `chartOption` derivation
 * logic instead, which is where the actual domain-specific behavior lives.
 */
/** Dynamic `import('echarts')` chunk-loading isn't reliably tracked by NgZone, so `fixture.whenStable()` alone can resolve before the chart actually finishes initializing — this adds a short real-time margin on top of it. */
function flushChartInit(): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, 50));
}

function setup(option: EChartsOption) {
  TestBed.configureTestingModule({ imports: [EChartComponent], providers: [provideTestAppEnvironment()] });
  const fixture = TestBed.createComponent(EChartComponent);
  fixture.componentRef.setInput('option', option);
  // echarts needs a real, non-zero clientWidth/clientHeight to render
  // into — Karma's default (unattached) fixture host has neither.
  document.body.appendChild(fixture.nativeElement);
  fixture.detectChanges();
  return fixture;
}

describe('EChartComponent', () => {
  afterEach(() => {
    document.querySelectorAll('app-echart').forEach((el) => el.remove());
  });

  it('renders a canvas or SVG element into the host after view init', async () => {
    const fixture = setup({ series: [{ type: 'pie', data: [{ name: 'A', value: 1 }, { name: 'B', value: 2 }] }] });
    await fixture.whenStable();
    await flushChartInit();
    const host = fixture.nativeElement.querySelector('.echart-host');
    expect(host.querySelector('canvas') ?? host.querySelector('svg')).toBeTruthy();
  });

  it('does not throw when the option input changes after the initial render', async () => {
    const fixture = setup({ series: [{ type: 'pie', data: [{ name: 'A', value: 1 }, { name: 'B', value: 2 }] }] });
    await fixture.whenStable();
    await flushChartInit();
    fixture.componentRef.setInput('option', { series: [{ type: 'pie', data: [{ name: 'A', value: 4 }, { name: 'B', value: 5 }] }] });
    expect(() => fixture.detectChanges()).not.toThrow();
  });

  it('disposes the chart and its resize observer on destroy without throwing', async () => {
    const fixture = setup({ series: [{ type: 'pie', data: [{ name: 'A', value: 1 }, { name: 'B', value: 2 }] }] });
    await fixture.whenStable();
    await flushChartInit();
    expect(() => fixture.destroy()).not.toThrow();
  });

  it('applies the aria-label to the host for accessibility', () => {
    const fixture = setup({ series: [] });
    fixture.componentRef.setInput('ariaLabel', 'Trade distribution');
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('.echart-host').getAttribute('aria-label')).toBe('Trade distribution');
  });
});
