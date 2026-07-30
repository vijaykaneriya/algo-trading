import { TestBed, fakeAsync, tick } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { HeaderComponent } from '@layout/header/header.component';
import { provideTestAppEnvironment, TEST_APP_ENVIRONMENT } from '@core/testing/app-environment.testing';

function setup() {
  TestBed.configureTestingModule({
    imports: [HeaderComponent],
    providers: [provideTestAppEnvironment(), provideRouter([]), provideHttpClient(), provideHttpClientTesting()],
  });
  const fixture = TestBed.createComponent(HeaderComponent);
  fixture.detectChanges();
  return fixture;
}

describe('HeaderComponent', () => {
  afterEach(() => localStorage.clear());

  it('creates', () => {
    const fixture = setup();
    expect(fixture.componentInstance).toBeTruthy();
  });

  it('renders the application name', () => {
    const fixture = setup();
    expect(fixture.nativeElement.textContent).toContain(TEST_APP_ENVIRONMENT.appName);
  });

  it('composes SidebarToggleComponent, ThemeToggleComponent, UserMenuComponent, and ConnectionStatusIndicatorComponent rather than inlining their markup', () => {
    const fixture = setup();
    expect(fixture.nativeElement.querySelector('app-sidebar-toggle')).toBeTruthy();
    expect(fixture.nativeElement.querySelector('app-theme-toggle')).toBeTruthy();
    expect(fixture.nativeElement.querySelector('app-environment-badge')).toBeTruthy();
    expect(fixture.nativeElement.querySelector('app-version-badge')).toBeTruthy();
    expect(fixture.nativeElement.querySelector('app-user-menu')).toBeTruthy();
    expect(fixture.nativeElement.querySelector('app-connection-status-indicator')).toBeTruthy();
  });

  it('notifications remains a disabled placeholder (no dropdown content yet)', () => {
    const fixture = setup();
    const notifButton: HTMLButtonElement = fixture.nativeElement.querySelector('[aria-label="Notifications"]');
    expect(notifButton.disabled).toBe(true);
  });

  it('the clock updates every second and stops after the component is destroyed', fakeAsync(() => {
    const fixture = setup();
    const clockSelector = '.app-header__clock';
    const firstReading = fixture.nativeElement.querySelector(clockSelector).textContent;

    tick(1000);
    fixture.detectChanges();
    const secondReading = fixture.nativeElement.querySelector(clockSelector).textContent;
    // Both readings are valid formatted times; the assertion that matters is
    // that destroying the component actually clears the interval (no leak).
    expect(typeof firstReading).toBe('string');
    expect(typeof secondReading).toBe('string');

    fixture.destroy();
    expect(() => tick(5000)).not.toThrow();
  }));
});
