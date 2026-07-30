import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { ConnectionStatusIndicatorComponent } from '@shared/components/connection-status-indicator/connection-status-indicator.component';
import { TokenService } from '@core/auth/token.service';
import { SessionService } from '@core/auth/session.service';
import { WEBSOCKET_CTOR } from '@core/tokens/websocket.token';
import { FakeWebSocket } from '@core/realtime/testing/fake-websocket';
import { provideTestAppEnvironment } from '@core/testing/app-environment.testing';

function setup() {
  FakeWebSocket.instances = [];
  TestBed.configureTestingModule({
    imports: [ConnectionStatusIndicatorComponent],
    providers: [
      provideTestAppEnvironment(),
      provideHttpClient(),
      provideHttpClientTesting(),
      provideRouter([]),
      { provide: WEBSOCKET_CTOR, useValue: FakeWebSocket },
    ],
  });
  const fixture = TestBed.createComponent(ConnectionStatusIndicatorComponent);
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

describe('ConnectionStatusIndicatorComponent', () => {
  afterEach(() => {
    localStorage.clear();
    sessionStorage.clear();
  });

  it('shows "Disconnected" with a neutral tone before authentication', () => {
    const fixture = setup();
    const el: HTMLElement = fixture.nativeElement;
    expect(el.querySelector('.status-indicator__label')?.textContent).toBe('Disconnected');
    expect(el.querySelector('.status-indicator__dot')?.getAttribute('data-tone')).toBe('neutral');
  });

  it('shows "Connecting" with an info tone and a pulsing dot once authenticated', () => {
    const fixture = setup();
    authenticate();
    fixture.detectChanges();

    const el: HTMLElement = fixture.nativeElement;
    expect(el.querySelector('.status-indicator__label')?.textContent).toBe('Connecting');
    expect(el.querySelector('.status-indicator__dot')?.getAttribute('data-tone')).toBe('info');
    expect(el.querySelector('.status-indicator__dot')?.classList).toContain('status-indicator__dot--pulse');
  });

  it('shows "Connected" with a success tone once the connection fully recovers', () => {
    const fixture = setup();
    authenticate();
    fixture.detectChanges();
    latestSocket().simulateOpen();
    fixture.detectChanges(); // SubscriptionManager resubscribes (none) and marks recovered

    const el: HTMLElement = fixture.nativeElement;
    expect(el.querySelector('.status-indicator__label')?.textContent).toBe('Connected');
    expect(el.querySelector('.status-indicator__dot')?.getAttribute('data-tone')).toBe('success');
    expect(el.querySelector('.status-indicator__dot')?.classList).not.toContain('status-indicator__dot--pulse');
  });

  it('exposes the connection state as a tooltip on the wrapping element', () => {
    const fixture = setup();
    const el: HTMLElement = fixture.nativeElement;
    expect(el.querySelector('.connection-status-indicator')?.getAttribute('title')).toBe('Realtime connection: Disconnected');
  });
});
