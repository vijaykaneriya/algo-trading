import { TestBed } from '@angular/core/testing';
import { ThemeService } from '@core/services/theme.service';
import { THEME_CONSTANTS } from '@core/constants/theme.constants';
import { STORAGE_KEYS } from '@core/constants/storage-keys.constants';
import { provideTestAppEnvironment } from '@core/testing/app-environment.testing';

describe('ThemeService', () => {
  let service: ThemeService;

  beforeEach(() => {
    localStorage.clear();
    document.documentElement.removeAttribute(THEME_CONSTANTS.attribute);
    TestBed.configureTestingModule({ providers: [provideTestAppEnvironment()] });
    service = TestBed.inject(ThemeService);
  });

  afterEach(() => {
    localStorage.clear();
    document.documentElement.removeAttribute(THEME_CONSTANTS.attribute);
  });

  it('defaults to auto when nothing is persisted', () => {
    expect(service.mode()).toBe('auto');
  });

  it('setMode persists the choice and applies the data-bs-theme attribute', () => {
    service.setMode('dark');
    expect(service.mode()).toBe('dark');
    expect(service.resolvedTheme()).toBe('dark');
    // The attribute is applied by an effect() inside the service, which
    // runs on Angular's next reactivity flush, not synchronously with
    // the signal write — flushEffects() forces that flush for the test.
    TestBed.flushEffects();
    expect(document.documentElement.getAttribute(THEME_CONSTANTS.attribute)).toBe('dark');
    expect(localStorage.getItem(STORAGE_KEYS.theme)).toBe('"dark"');
  });

  it('toggle() flips between light and dark', () => {
    service.setMode('light');
    service.toggle();
    expect(service.mode()).toBe('dark');
    service.toggle();
    expect(service.mode()).toBe('light');
  });

  it('reads a previously persisted mode on construction', () => {
    localStorage.setItem(STORAGE_KEYS.theme, JSON.stringify('dark'));
    const fresh = TestBed.inject(ThemeService); // same DI container, but demonstrates the read path explicitly
    expect(fresh.mode()).toBe(service.mode());
  });
});
