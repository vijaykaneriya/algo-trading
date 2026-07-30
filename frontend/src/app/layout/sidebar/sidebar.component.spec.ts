import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { signal } from '@angular/core';
import { SidebarComponent } from '@layout/sidebar/sidebar.component';
import { SidebarStateService } from '@core/services/sidebar-state.service';
import { WindowService } from '@core/services/window.service';
import { provideTestAppEnvironment } from '@core/testing/app-environment.testing';

/** Same deterministic-viewport approach as sidebar-state.service.spec.ts. */
class FakeWindowService {
  readonly isMobile = signal(false);
}

function setup(isMobile = false) {
  TestBed.configureTestingModule({
    imports: [SidebarComponent],
    providers: [
      provideTestAppEnvironment(),
      provideRouter([]),
      { provide: WindowService, useClass: FakeWindowService },
    ],
  });
  (TestBed.inject(WindowService) as unknown as FakeWindowService).isMobile.set(isMobile);
  const fixture = TestBed.createComponent(SidebarComponent);
  fixture.detectChanges();
  return { fixture, sidebar: TestBed.inject(SidebarStateService) };
}

describe('SidebarComponent', () => {
  afterEach(() => localStorage.clear());

  it('creates and renders the placeholder navigation menu', () => {
    const { fixture } = setup();
    expect(fixture.componentInstance).toBeTruthy();
    expect(fixture.nativeElement.querySelector('app-navigation-menu')).toBeTruthy();
  });

  it('reflects collapsed state on desktop via the is-collapsed class', () => {
    const { fixture, sidebar } = setup(false);
    const nav: HTMLElement = fixture.nativeElement.querySelector('nav');
    expect(nav.classList.contains('is-collapsed')).toBe(false);

    sidebar.toggleExpanded();
    fixture.detectChanges();
    expect(nav.classList.contains('is-collapsed')).toBe(true);
  });

  it('on mobile, renders the overlay class and starts hidden', () => {
    const { fixture } = setup(true);
    const nav: HTMLElement = fixture.nativeElement.querySelector('nav');
    expect(nav.classList.contains('app-sidebar--mobile-overlay')).toBe(true);
    expect(nav.classList.contains('is-mobile-hidden')).toBe(true);
  });

  it('the pin toggle button renders on desktop', () => {
    const { fixture } = setup(false);
    expect(fixture.nativeElement.querySelector('[aria-pressed]')).toBeTruthy();
  });

  it('the pin toggle button does not render on mobile', () => {
    const { fixture } = setup(true);
    expect(fixture.nativeElement.querySelector('[aria-pressed]')).toBeFalsy();
  });

  it('togglePinned updates the pin button aria-pressed state', () => {
    const { fixture, sidebar } = setup(false);
    const pinButton: HTMLButtonElement = fixture.nativeElement.querySelector('[aria-pressed]');
    expect(pinButton.getAttribute('aria-pressed')).toBe('false');

    sidebar.togglePinned();
    fixture.detectChanges();
    expect(pinButton.getAttribute('aria-pressed')).toBe('true');
  });

  it('moves focus into the nav when the mobile overlay opens', () => {
    const { fixture, sidebar } = setup(true);
    const nav: HTMLElement = fixture.nativeElement.querySelector('nav');
    spyOn(nav, 'focus');

    sidebar.toggleMobileOpen();
    fixture.detectChanges();

    expect(nav.focus).toHaveBeenCalled();
  });
});
