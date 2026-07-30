import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { signal } from '@angular/core';
import { ShellComponent } from '@layout/shell/shell.component';
import { SidebarStateService } from '@core/services/sidebar-state.service';
import { WindowService } from '@core/services/window.service';
import { provideTestAppEnvironment } from '@core/testing/app-environment.testing';

class FakeWindowService {
  readonly isMobile = signal(false);
}

function setup(isMobile = false) {
  TestBed.configureTestingModule({
    imports: [ShellComponent],
    providers: [
      provideTestAppEnvironment(),
      provideRouter([]),
      provideHttpClient(),
      provideHttpClientTesting(),
      { provide: WindowService, useClass: FakeWindowService },
    ],
  });
  (TestBed.inject(WindowService) as unknown as FakeWindowService).isMobile.set(isMobile);
  const fixture = TestBed.createComponent(ShellComponent);
  fixture.detectChanges();
  return { fixture, sidebar: TestBed.inject(SidebarStateService) };
}

describe('ShellComponent', () => {
  afterEach(() => localStorage.clear());

  it('creates and composes every shell region plus the toast host', () => {
    const { fixture } = setup();
    expect(fixture.componentInstance).toBeTruthy();
    expect(fixture.nativeElement.querySelector('app-header')).toBeTruthy();
    expect(fixture.nativeElement.querySelector('app-sidebar')).toBeTruthy();
    expect(fixture.nativeElement.querySelector('app-footer')).toBeTruthy();
    expect(fixture.nativeElement.querySelector('app-breadcrumb')).toBeTruthy();
    expect(fixture.nativeElement.querySelector('app-toast-host')).toBeTruthy();
    expect(fixture.nativeElement.querySelector('router-outlet')).toBeTruthy();
  });

  it('renders no mobile backdrop on desktop', () => {
    const { fixture } = setup(false);
    expect(fixture.nativeElement.querySelector('.app-shell__backdrop')).toBeFalsy();
  });

  it('renders no mobile backdrop on mobile while the sidebar is closed', () => {
    const { fixture } = setup(true);
    expect(fixture.nativeElement.querySelector('.app-shell__backdrop')).toBeFalsy();
  });

  it('renders the mobile backdrop once the mobile sidebar is open', () => {
    const { fixture, sidebar } = setup(true);
    sidebar.toggleMobileOpen();
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('.app-shell__backdrop')).toBeTruthy();
  });

  it('clicking the backdrop closes the mobile sidebar', () => {
    const { fixture, sidebar } = setup(true);
    sidebar.toggleMobileOpen();
    fixture.detectChanges();
    expect(sidebar.mobileOpen()).toBe(true);

    const backdrop: HTMLButtonElement = fixture.nativeElement.querySelector('.app-shell__backdrop');
    backdrop.click();
    fixture.detectChanges();

    expect(sidebar.mobileOpen()).toBe(false);
    expect(fixture.nativeElement.querySelector('.app-shell__backdrop')).toBeFalsy();
  });
});
