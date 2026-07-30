import { TestBed } from '@angular/core/testing';
import { signal } from '@angular/core';
import { SidebarStateService } from '@core/services/sidebar-state.service';
import { WindowService } from '@core/services/window.service';
import { STORAGE_KEYS } from '@core/constants/storage-keys.constants';
import { provideTestAppEnvironment } from '@core/testing/app-environment.testing';

// isMobile() otherwise reflects the REAL test-runner browser viewport,
// which makes toggleExpanded()'s desktop/mobile branch non-deterministic
// across environments (headless Chrome's default window can be narrow
// enough to count as "mobile"). Overriding WindowService with a fake
// keeps these tests deterministic regardless of the actual test runner.
class FakeWindowService {
  readonly isMobile = signal(false);
}

function configure(isMobile = false): SidebarStateService {
  TestBed.configureTestingModule({
    providers: [provideTestAppEnvironment(), { provide: WindowService, useClass: FakeWindowService }],
  });
  const service = TestBed.inject(SidebarStateService);
  (TestBed.inject(WindowService) as unknown as FakeWindowService).isMobile.set(isMobile);
  return service;
}

describe('SidebarStateService', () => {
  afterEach(() => localStorage.clear());

  it('defaults to expanded, unpinned, mobile closed', () => {
    localStorage.clear();
    const service = configure();
    expect(service.expanded()).toBe(true);
    expect(service.collapsed()).toBe(false);
    expect(service.pinned()).toBe(false);
    expect(service.mobileOpen()).toBe(false);
  });

  it('toggleExpanded flips expanded/collapsed on desktop and persists it', () => {
    localStorage.clear();
    const service = configure(false);
    service.toggleExpanded();
    expect(service.expanded()).toBe(false);
    expect(service.collapsed()).toBe(true);
    expect(localStorage.getItem(STORAGE_KEYS.sidebarExpanded)).toBe('false');
  });

  it('toggleExpanded on mobile toggles mobileOpen instead of expanded', () => {
    localStorage.clear();
    const service = configure(true);
    service.toggleExpanded();
    expect(service.mobileOpen()).toBe(true);
    expect(service.expanded()).toBe(true); // unchanged — desktop state is untouched by mobile interaction
  });

  it('togglePinned flips pinned and persists it', () => {
    localStorage.clear();
    const service = configure();
    service.togglePinned();
    expect(service.pinned()).toBe(true);
    expect(localStorage.getItem(STORAGE_KEYS.sidebarPinned)).toBe('true');
  });

  it('closeMobile forces mobileOpen to false', () => {
    localStorage.clear();
    const service = configure();
    service.toggleMobileOpen();
    expect(service.mobileOpen()).toBe(true);
    service.closeMobile();
    expect(service.mobileOpen()).toBe(false);
  });
});
