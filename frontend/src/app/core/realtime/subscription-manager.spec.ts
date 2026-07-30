import { TestBed } from '@angular/core/testing';
import { ConnectionManager } from '@core/realtime/connection-manager';
import { SubscriptionManager } from '@core/realtime/subscription-manager';
import { WEBSOCKET_CTOR } from '@core/tokens/websocket.token';
import { FakeWebSocket } from '@core/realtime/testing/fake-websocket';
import { provideTestAppEnvironment } from '@core/testing/app-environment.testing';
import type { RealtimeConfig } from '@core/realtime/models/realtime-config.model';

const CONFIG: RealtimeConfig = {
  url: 'ws://localhost/ws?token=abc',
  reconnect: { enabled: true, initialDelayMs: 1000, maxDelayMs: 8000, backoffMultiplier: 2, maxAttempts: 3 },
  heartbeat: { enabled: true, intervalMs: 5000, timeoutMs: 12000, pingMessage: { type: 'ping' } },
  connectionTimeoutMs: 4000,
  debug: false,
};

function setup() {
  FakeWebSocket.instances = [];
  TestBed.configureTestingModule({
    providers: [provideTestAppEnvironment(), { provide: WEBSOCKET_CTOR, useValue: FakeWebSocket }],
  });
  const connectionManager = TestBed.inject(ConnectionManager);
  const subscriptionManager = TestBed.inject(SubscriptionManager);
  return { connectionManager, subscriptionManager };
}

function latestSocket(): FakeWebSocket {
  return FakeWebSocket.instances[FakeWebSocket.instances.length - 1];
}

/** Opens the connection and lets the recovering→connected handshake settle (no subscriptions yet). */
function connectAndSettle(connectionManager: ConnectionManager): void {
  connectionManager.connect(CONFIG);
  latestSocket().simulateOpen();
  TestBed.flushEffects();
}

describe('SubscriptionManager', () => {
  it('starts with no subscribed channels', () => {
    const { subscriptionManager } = setup();
    expect(subscriptionManager.subscribedChannels()).toEqual([]);
  });

  it('subscribe() tracks the channel and sends a subscribe message once connected', () => {
    const { connectionManager, subscriptionManager } = setup();
    connectAndSettle(connectionManager);

    subscriptionManager.subscribe('market', 'NIFTY');

    expect(subscriptionManager.subscribedChannels()).toEqual(['market:NIFTY']);
    const sent = latestSocket().sentMessages.map((m) => JSON.parse(m));
    expect(sent).toContain(jasmine.objectContaining({ type: 'subscribe', topic: 'market', channel: 'NIFTY' }));
  });

  it('topic without a channel and topic with a channel are distinct subscription keys', () => {
    const { connectionManager, subscriptionManager } = setup();
    connectAndSettle(connectionManager);

    subscriptionManager.subscribe('market');
    subscriptionManager.subscribe('market', 'NIFTY');

    expect(subscriptionManager.subscribedChannels().sort()).toEqual(['market', 'market:NIFTY']);
  });

  it('subscribing to the same topic/channel twice shares one wire subscription (reference counted)', () => {
    const { connectionManager, subscriptionManager } = setup();
    connectAndSettle(connectionManager);

    subscriptionManager.subscribe('market', 'NIFTY');
    subscriptionManager.subscribe('market', 'NIFTY');

    expect(subscriptionManager.subscribedChannels()).toEqual(['market:NIFTY']);
    const subscribeMessages = latestSocket()
      .sentMessages.map((m) => JSON.parse(m))
      .filter((m) => m.type === 'subscribe');
    expect(subscribeMessages.length).toBe(1);
  });

  it('unsubscribe() only sends the wire message once the last subscriber leaves', () => {
    const { connectionManager, subscriptionManager } = setup();
    connectAndSettle(connectionManager);

    subscriptionManager.subscribe('market', 'NIFTY');
    subscriptionManager.subscribe('market', 'NIFTY');

    subscriptionManager.unsubscribe('market', 'NIFTY');
    expect(subscriptionManager.subscribedChannels()).toEqual(['market:NIFTY']);
    expect(latestSocket().sentMessages.some((m) => JSON.parse(m).type === 'unsubscribe')).toBe(false);

    subscriptionManager.unsubscribe('market', 'NIFTY');
    expect(subscriptionManager.subscribedChannels()).toEqual([]);
    expect(latestSocket().sentMessages.some((m) => JSON.parse(m).type === 'unsubscribe')).toBe(true);
  });

  it('unsubscribe() from an unknown topic is a no-op', () => {
    const { connectionManager, subscriptionManager } = setup();
    connectAndSettle(connectionManager);

    expect(() => subscriptionManager.unsubscribe('never-subscribed')).not.toThrow();
    expect(subscriptionManager.subscribedChannels()).toEqual([]);
    expect(latestSocket().sentMessages.length).toBe(0);
  });

  it('resends every active subscription when the connection recovers (reconnect)', () => {
    const { connectionManager, subscriptionManager } = setup();
    connectAndSettle(connectionManager);
    subscriptionManager.subscribe('market', 'NIFTY');
    subscriptionManager.subscribe('orders');

    latestSocket().simulateClose();
    connectionManager.reconnect();
    latestSocket().simulateOpen();
    TestBed.flushEffects();

    const subscribeTopics = latestSocket()
      .sentMessages.map((m) => JSON.parse(m))
      .filter((m) => m.type === 'subscribe')
      .map((m) => m.topic);
    expect(subscribeTopics.sort()).toEqual(['market', 'orders']);
    expect(connectionManager.state()).toBe('connected');
  });

  it('a fresh connection with zero subscriptions still settles to connected (no subscriptions to resend)', () => {
    const { connectionManager } = setup();
    connectAndSettle(connectionManager);
    expect(connectionManager.state()).toBe('connected');
  });

  it('subscribing before the socket is open registers the subscription and resends it once recovering fires', () => {
    const { connectionManager, subscriptionManager } = setup();
    connectionManager.connect(CONFIG);

    subscriptionManager.subscribe('market', 'NIFTY');
    expect(subscriptionManager.subscribedChannels()).toEqual(['market:NIFTY']);

    latestSocket().simulateOpen();
    TestBed.flushEffects();

    const subscribeMessages = latestSocket()
      .sentMessages.map((m) => JSON.parse(m))
      .filter((m) => m.type === 'subscribe' && m.topic === 'market');
    expect(subscribeMessages.length).toBe(1);
    expect(connectionManager.state()).toBe('connected');
  });
});
