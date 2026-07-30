import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { RealtimeService } from '@core/realtime/realtime.service';
import { TokenService } from '@core/auth/token.service';
import { SessionService } from '@core/auth/session.service';
import { WEBSOCKET_CTOR } from '@core/tokens/websocket.token';
import { FakeWebSocket } from '@core/realtime/testing/fake-websocket';
import { provideTestAppEnvironment, TEST_APP_ENVIRONMENT } from '@core/testing/app-environment.testing';

function setup() {
  FakeWebSocket.instances = [];
  TestBed.configureTestingModule({
    providers: [
      provideTestAppEnvironment(),
      provideHttpClient(),
      provideHttpClientTesting(),
      provideRouter([]),
      { provide: WEBSOCKET_CTOR, useValue: FakeWebSocket },
    ],
  });
  const realtime = TestBed.inject(RealtimeService);
  const tokens = TestBed.inject(TokenService);
  const session = TestBed.inject(SessionService);
  return { realtime, tokens, session };
}

function latestSocket(): FakeWebSocket {
  return FakeWebSocket.instances[FakeWebSocket.instances.length - 1];
}

function authenticate(tokens: TokenService, session: SessionService, accessToken = 'access-123'): void {
  tokens.setTokens({ accessToken }, true);
  session.activate();
  TestBed.flushEffects();
}

describe('RealtimeService', () => {
  afterEach(() => {
    localStorage.clear();
    sessionStorage.clear();
  });

  it('does not connect while unauthenticated', () => {
    const { realtime } = setup();
    expect(realtime.connectionState()).toBe('disconnected');
    expect(FakeWebSocket.instances.length).toBe(0);
  });

  it('automatically connects, appending the access token, once the user becomes authenticated', () => {
    const { realtime, tokens, session } = setup();
    authenticate(tokens, session);

    expect(realtime.connectionState()).toBe('connecting');
    expect(latestSocket().url).toBe(`${TEST_APP_ENVIRONMENT.wsBaseUrl}?token=access-123`);
  });

  it('automatically disconnects when the session ends', () => {
    const { realtime, tokens, session } = setup();
    authenticate(tokens, session);
    latestSocket().simulateOpen();

    session.expire('unauthenticated');
    TestBed.flushEffects();
    expect(realtime.connectionState()).toBe('closing'); // client-initiated close message sent; the fake socket only fires onclose when told to

    latestSocket().simulateClose(1000, 'client disconnect');
    expect(realtime.connectionState()).toBe('closed');
  });

  it('connect() without a stored access token warns and skips, leaving the state disconnected', () => {
    const { realtime, session } = setup();
    session.activate(); // authenticated per SessionService, but no token stored
    TestBed.flushEffects();

    expect(realtime.connectionState()).toBe('disconnected');
    expect(FakeWebSocket.instances.length).toBe(0);
  });

  it('isConnected is true only once the connection has fully recovered', () => {
    const { realtime, tokens, session } = setup();
    authenticate(tokens, session);
    expect(realtime.isConnected()).toBe(false);

    latestSocket().simulateOpen();
    expect(realtime.isConnected()).toBe(false); // recovering — SubscriptionManager's effect hasn't flushed yet

    TestBed.flushEffects();
    // no active subscriptions — resubscribeAll() calls markRecovered() unconditionally
    expect(realtime.isConnected()).toBe(true);
  });

  it('subscribe()/unsubscribe() delegate to the shared SubscriptionManager and reflect in subscribedChannels', () => {
    const { realtime, tokens, session } = setup();
    authenticate(tokens, session);
    latestSocket().simulateOpen();

    realtime.subscribe('market', 'NIFTY');
    expect(realtime.subscribedChannels()).toEqual(['market:NIFTY']);

    realtime.unsubscribe('market', 'NIFTY');
    expect(realtime.subscribedChannels()).toEqual([]);
  });

  it('incomingEvents reflects parsed events, and on(category) streams matching events', () => {
    const { realtime, tokens, session } = setup();
    authenticate(tokens, session);
    latestSocket().simulateOpen();

    const received: string[] = [];
    realtime.on('order').subscribe((envelope) => received.push(envelope.type));

    latestSocket().simulateMessage(JSON.stringify({ category: 'order', type: 'filled' }));
    latestSocket().simulateMessage(JSON.stringify({ category: 'market', type: 'tick' }));

    expect(received).toEqual(['filled']);
    expect(realtime.incomingEvents().map((e) => e.type)).toEqual(['filled', 'tick']);
  });

  it('notificationCount increments on notification-category events and resetNotificationCount() clears it', () => {
    const { realtime, tokens, session } = setup();
    authenticate(tokens, session);
    latestSocket().simulateOpen();

    expect(realtime.notificationCount()).toBe(0);
    latestSocket().simulateMessage(JSON.stringify({ category: 'notification', type: 'info', payload: { message: 'hi' } }));
    latestSocket().simulateMessage(JSON.stringify({ category: 'notification', type: 'warning' }));
    expect(realtime.notificationCount()).toBe(2);

    realtime.resetNotificationCount();
    expect(realtime.notificationCount()).toBe(0);
  });

  it('reconnect() delegates to the shared ConnectionManager', () => {
    const { realtime, tokens, session } = setup();
    authenticate(tokens, session);
    latestSocket().simulateOpen();
    latestSocket().simulateClose();

    realtime.reconnect();
    expect(realtime.connectionState()).toBe('connecting');
  });
});
