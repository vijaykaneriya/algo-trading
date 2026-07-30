import { TestBed } from '@angular/core/testing';
import { WindowService } from '@core/services/window.service';
import { WINDOW } from '@core/tokens/window.token';
import { LAYOUT_BREAKPOINTS } from '@core/constants/layout.constants';
import { provideTestAppEnvironment } from '@core/testing/app-environment.testing';

/** A minimal fake of the `Window` surface WindowService actually touches — real `window` resize events can't be dispatched deterministically in a test. */
class FakeWindow {
  // Must be >= LAYOUT_BREAKPOINTS.xxl to genuinely resolve to 'desktop' —
  // 1200 (a common "just laptop-sized" width) was wrongly assumed
  // 'desktop' here originally; resolveLayoutMode's real boundary is xxl (1400).
  innerWidth = 1500;
  innerHeight = 900;
  private readonly listeners: Record<string, (() => void)[]> = {};

  addEventListener(type: string, listener: () => void): void {
    (this.listeners[type] ??= []).push(listener);
  }

  removeEventListener(type: string, listener: () => void): void {
    this.listeners[type] = (this.listeners[type] ?? []).filter((l) => l !== listener);
  }

  fireResize(width: number, height = 800): void {
    this.innerWidth = width;
    this.innerHeight = height;
    for (const listener of this.listeners['resize'] ?? []) {
      listener();
    }
  }
}

function configure(): { service: WindowService; fakeWindow: FakeWindow } {
  const fakeWindow = new FakeWindow();
  TestBed.configureTestingModule({
    providers: [provideTestAppEnvironment(), { provide: WINDOW, useValue: fakeWindow }],
  });
  return { service: TestBed.inject(WindowService), fakeWindow };
}

describe('WindowService', () => {
  it('reads the initial width/height/layoutMode from the injected window', () => {
    const { service } = configure();
    expect(service.width()).toBe(1500);
    expect(service.height()).toBe(900);
    expect(service.layoutMode()).toBe('desktop');
    expect(service.isMobile()).toBe(false);
  });

  it('updates width/height/layoutMode/isMobile on resize', () => {
    const { service, fakeWindow } = configure();
    fakeWindow.fireResize(LAYOUT_BREAKPOINTS.md - 1);
    expect(service.width()).toBe(LAYOUT_BREAKPOINTS.md - 1);
    expect(service.layoutMode()).toBe('mobile');
    expect(service.isMobile()).toBe(true);
  });

  it('classifies every breakpoint boundary correctly', () => {
    const { service, fakeWindow } = configure();

    fakeWindow.fireResize(LAYOUT_BREAKPOINTS.md - 1);
    expect(service.layoutMode()).toBe('mobile');

    fakeWindow.fireResize(LAYOUT_BREAKPOINTS.md);
    expect(service.layoutMode()).toBe('tablet');

    fakeWindow.fireResize(LAYOUT_BREAKPOINTS.lg);
    expect(service.layoutMode()).toBe('laptop');

    fakeWindow.fireResize(LAYOUT_BREAKPOINTS.xxl);
    expect(service.layoutMode()).toBe('desktop');
  });

  it('removes the resize listener on destroy', () => {
    const { service, fakeWindow } = configure();
    service.ngOnDestroy();
    fakeWindow.fireResize(300); // should be a no-op now — no listener left to react
    expect(service.width()).toBe(1500);
  });
});
