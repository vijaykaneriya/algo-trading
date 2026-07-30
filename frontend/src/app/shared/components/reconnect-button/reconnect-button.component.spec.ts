import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { ReconnectButtonComponent } from '@shared/components/reconnect-button/reconnect-button.component';
import { RealtimeService } from '@core/realtime/realtime.service';
import { TokenService } from '@core/auth/token.service';
import { SessionService } from '@core/auth/session.service';
import { WEBSOCKET_CTOR } from '@core/tokens/websocket.token';
import { FakeWebSocket } from '@core/realtime/testing/fake-websocket';
import { provideTestAppEnvironment } from '@core/testing/app-environment.testing';

function setup() {
  FakeWebSocket.instances = [];
  TestBed.configureTestingModule({
    imports: [ReconnectButtonComponent],
    providers: [
      provideTestAppEnvironment(),
      provideHttpClient(),
      provideHttpClientTesting(),
      provideRouter([]),
      { provide: WEBSOCKET_CTOR, useValue: FakeWebSocket },
    ],
  });
  const fixture = TestBed.createComponent(ReconnectButtonComponent);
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

function button(fixture: { nativeElement: HTMLElement }): HTMLButtonElement {
  return fixture.nativeElement.querySelector('button') as HTMLButtonElement;
}

describe('ReconnectButtonComponent', () => {
  afterEach(() => {
    localStorage.clear();
    sessionStorage.clear();
  });

  it('is enabled while disconnected (nothing ever attempted)', () => {
    const fixture = setup();
    expect(button(fixture).disabled).toBe(false);
  });

  it('is disabled while connecting/reconnecting, to avoid racing the automatic retry loop', () => {
    const fixture = setup();
    authenticate();
    fixture.detectChanges();

    expect(button(fixture).disabled).toBe(true);
  });

  it('is disabled while connected', () => {
    const fixture = setup();
    authenticate();
    fixture.detectChanges();
    latestSocket().simulateOpen();
    fixture.detectChanges();

    expect(button(fixture).disabled).toBe(true);
  });

  it('clicking it while enabled (disconnected) calls RealtimeService.reconnect()', () => {
    const fixture = setup();
    const realtime = TestBed.inject(RealtimeService);
    const reconnectSpy = spyOn(realtime, 'reconnect').and.callThrough();

    button(fixture).click();
    expect(reconnectSpy).toHaveBeenCalled();
  });

  it('stays disabled while an automatic retry is scheduled (reconnecting), not just while connecting', () => {
    const fixture = setup();
    authenticate();
    fixture.detectChanges();
    latestSocket().simulateClose(); // schedules a retry — state moves to 'reconnecting'
    fixture.detectChanges();
    expect(button(fixture).disabled).toBe(true);
  });
});
