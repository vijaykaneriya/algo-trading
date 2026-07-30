import { TestBed, fakeAsync, tick } from '@angular/core/testing';
import { WINDOW } from '@core/tokens/window.token';
import { IdleSessionService } from '@core/auth/idle-session.service';
import { AUTH_CONSTANTS } from '@core/constants/auth.constants';

class FakeWindow {
  private readonly listeners: Record<string, ((event: unknown) => void)[]> = {};

  addEventListener(type: string, listener: (event: unknown) => void): void {
    (this.listeners[type] ??= []).push(listener);
  }

  removeEventListener(type: string, listener: (event: unknown) => void): void {
    this.listeners[type] = (this.listeners[type] ?? []).filter((l) => l !== listener);
  }

  fire(type: string): void {
    for (const listener of this.listeners[type] ?? []) {
      listener({});
    }
  }

  listenerCount(type: string): number {
    return (this.listeners[type] ?? []).length;
  }
}

describe('IdleSessionService', () => {
  let fakeWindow: FakeWindow;

  beforeEach(() => {
    fakeWindow = new FakeWindow();
    TestBed.configureTestingModule({ providers: [{ provide: WINDOW, useValue: fakeWindow }] });
  });

  it('is not idle immediately after construction', () => {
    const service = TestBed.inject(IdleSessionService);
    expect(service.isIdle()).toBe(false);
    expect(service.isIdleWarning()).toBe(false);
  });

  it('becomes idle once idleTimeoutMs elapses with no activity', fakeAsync(() => {
    const service = TestBed.inject(IdleSessionService);
    tick(AUTH_CONSTANTS.idleTimeoutMs + 1000);
    expect(service.isIdle()).toBe(true);
    discardRemainingInterval(service);
  }));

  it('shows an idle warning inside the warning window, before full idle', fakeAsync(() => {
    const service = TestBed.inject(IdleSessionService);
    tick(AUTH_CONSTANTS.idleTimeoutMs - AUTH_CONSTANTS.idleWarningMs + 1000);
    expect(service.isIdleWarning()).toBe(true);
    expect(service.isIdle()).toBe(false);
    discardRemainingInterval(service);
  }));

  it('a tracked activity event resets the idle timer', fakeAsync(() => {
    const service = TestBed.inject(IdleSessionService);
    tick(AUTH_CONSTANTS.idleTimeoutMs - 1000);
    fakeWindow.fire('keydown');
    tick(2000);
    expect(service.isIdle()).toBe(false);
    discardRemainingInterval(service);
  }));

  it('recordActivity() resets the idle timer directly', fakeAsync(() => {
    const service = TestBed.inject(IdleSessionService);
    tick(AUTH_CONSTANTS.idleTimeoutMs - 1000);
    service.recordActivity();
    tick(2000);
    expect(service.isIdle()).toBe(false);
    discardRemainingInterval(service);
  }));

  it('ngOnDestroy removes activity listeners and stops the tick interval', fakeAsync(() => {
    const service = TestBed.inject(IdleSessionService);
    expect(fakeWindow.listenerCount('mousedown')).toBeGreaterThan(0);
    service.ngOnDestroy();
    expect(fakeWindow.listenerCount('mousedown')).toBe(0);
    expect(() => tick(AUTH_CONSTANTS.idleTimeoutMs)).not.toThrow();
  }));

  // fakeAsync requires every interval started inside its zone to be cleared before the test ends.
  function discardRemainingInterval(service: IdleSessionService): void {
    service.ngOnDestroy();
  }
});
