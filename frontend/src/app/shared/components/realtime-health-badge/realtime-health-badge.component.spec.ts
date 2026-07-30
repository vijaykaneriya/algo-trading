import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { RealtimeHealthBadgeComponent } from '@shared/components/realtime-health-badge/realtime-health-badge.component';
import { TokenService } from '@core/auth/token.service';
import { SessionService } from '@core/auth/session.service';
import { WEBSOCKET_CTOR } from '@core/tokens/websocket.token';
import { FakeWebSocket } from '@core/realtime/testing/fake-websocket';
import { provideTestAppEnvironment } from '@core/testing/app-environment.testing';

function setup() {
  FakeWebSocket.instances = [];
  TestBed.configureTestingModule({
    imports: [RealtimeHealthBadgeComponent],
    providers: [
      provideTestAppEnvironment(),
      provideHttpClient(),
      provideHttpClientTesting(),
      provideRouter([]),
      { provide: WEBSOCKET_CTOR, useValue: FakeWebSocket },
    ],
  });
  const fixture = TestBed.createComponent(RealtimeHealthBadgeComponent);
  fixture.detectChanges();
  return fixture;
}

function latestSocket(): FakeWebSocket {
  return FakeWebSocket.instances[FakeWebSocket.instances.length - 1];
}

function authenticate(): void {
  TestBed.inject(TokenService).setTokens({ accessToken: 'access-123' }, true);
  TestBed.inject(SessionService).activate();
}

function badge(fixture: { nativeElement: HTMLElement }): HTMLElement {
  return fixture.nativeElement.querySelector('.badge') as HTMLElement;
}

describe('RealtimeHealthBadgeComponent', () => {
  afterEach(() => {
    localStorage.clear();
    sessionStorage.clear();
  });

  it('shows "Unknown" with a secondary badge before any connection attempt', () => {
    const fixture = setup();
    expect(badge(fixture).textContent?.trim()).toBe('Unknown');
    expect(badge(fixture).className).toContain('text-bg-secondary');
  });

  it('shows "Healthy" with a success badge once connected with a fresh heartbeat', () => {
    const fixture = setup();
    authenticate();
    fixture.detectChanges();
    latestSocket().simulateOpen();
    fixture.detectChanges();

    expect(badge(fixture).textContent?.trim()).toBe('Healthy');
    expect(badge(fixture).className).toContain('text-bg-success');
  });

  it('shows "Degraded" with a warning badge while reconnecting', () => {
    const fixture = setup();
    authenticate();
    fixture.detectChanges();
    latestSocket().simulateOpen();
    fixture.detectChanges();
    latestSocket().simulateClose();
    fixture.detectChanges();

    expect(badge(fixture).textContent?.trim()).toBe('Degraded');
    expect(badge(fixture).className).toContain('text-bg-warning');
  });
});
