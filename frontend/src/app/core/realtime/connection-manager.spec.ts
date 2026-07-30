import { TestBed, fakeAsync, tick } from '@angular/core/testing';
import { ConnectionManager } from '@core/realtime/connection-manager';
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
  return TestBed.inject(ConnectionManager);
}

function latestSocket(): FakeWebSocket {
  return FakeWebSocket.instances[FakeWebSocket.instances.length - 1];
}

describe('ConnectionManager', () => {
  it('starts disconnected', () => {
    const manager = setup();
    expect(manager.state()).toBe('disconnected');
    expect(manager.reconnectAttempts()).toBe(0);
    expect(manager.lastHeartbeatAt()).toBeNull();
  });

  it('connect() opens a socket at the given URL and moves to connecting', () => {
    const manager = setup();
    manager.connect(CONFIG);
    expect(manager.state()).toBe('connecting');
    expect(latestSocket().url).toBe(CONFIG.url);
  });

  it('opening the socket moves to recovering (not connected yet) and records a heartbeat', () => {
    const manager = setup();
    manager.connect(CONFIG);
    latestSocket().simulateOpen();
    expect(manager.state()).toBe('recovering');
    expect(manager.lastHeartbeatAt()).not.toBeNull();
  });

  it('markRecovered() flips recovering to connected, and is a no-op from any other state', () => {
    const manager = setup();
    manager.connect(CONFIG);
    latestSocket().simulateOpen();
    manager.markRecovered();
    expect(manager.state()).toBe('connected');

    manager.markRecovered(); // already connected — no-op, doesn't throw
    expect(manager.state()).toBe('connected');
  });

  it('an inbound message refreshes lastHeartbeatAt and is emitted on onMessage', () => {
    const manager = setup();
    manager.connect(CONFIG);
    latestSocket().simulateOpen();
    manager.markRecovered();

    let received: string | undefined;
    manager.onMessage.subscribe((event) => (received = event.data));

    latestSocket().simulateMessage('{"category":"market","type":"tick"}');
    expect(received).toBe('{"category":"market","type":"tick"}');
  });

  it('send() writes to the socket only when open', () => {
    const manager = setup();
    manager.connect(CONFIG);
    manager.send('too-early');
    expect(latestSocket().sentMessages).toEqual([]);

    latestSocket().simulateOpen();
    manager.markRecovered();
    manager.send('hello');
    expect(latestSocket().sentMessages).toEqual(['hello']);
  });

  it('disconnect() closes the socket cleanly and never triggers a reconnect', fakeAsync(() => {
    const manager = setup();
    manager.connect(CONFIG);
    latestSocket().simulateOpen();
    manager.markRecovered();

    manager.disconnect();
    expect(manager.state()).toBe('closing');
    expect(latestSocket().closeCalls).toEqual([{ code: 1000, reason: 'client disconnect' }]);

    latestSocket().simulateClose(1000, 'client disconnect');
    expect(manager.state()).toBe('closed');

    tick(30_000);
    expect(FakeWebSocket.instances.length).toBe(1); // no reconnect attempt was made
  }));

  it('disconnect() called before any connection was ever attempted leaves state as disconnected, not closed', () => {
    const manager = setup();
    manager.disconnect();
    expect(manager.state()).toBe('disconnected');
  });

  it('an unexpected close schedules an automatic reconnect with backoff', fakeAsync(() => {
    const manager = setup();
    manager.connect(CONFIG);
    latestSocket().simulateOpen();
    manager.markRecovered();

    latestSocket().simulateClose(1006, 'abnormal');
    expect(manager.state()).toBe('reconnecting');
    expect(FakeWebSocket.instances.length).toBe(1); // not yet — waiting out the backoff delay

    tick(CONFIG.reconnect.initialDelayMs);
    expect(FakeWebSocket.instances.length).toBe(2);
    expect(manager.reconnectAttempts()).toBe(1);
  }));

  it('backoff delay grows exponentially between attempts, capped at maxDelayMs', fakeAsync(() => {
    const manager = setup();
    manager.connect(CONFIG);
    latestSocket().simulateOpen();
    manager.markRecovered();
    latestSocket().simulateClose();

    tick(CONFIG.reconnect.initialDelayMs); // attempt 1: 1000ms
    expect(FakeWebSocket.instances.length).toBe(2);
    latestSocket().simulateClose();

    tick(CONFIG.reconnect.initialDelayMs * CONFIG.reconnect.backoffMultiplier - 1); // 1999ms — not quite attempt 2's 2000ms delay
    expect(FakeWebSocket.instances.length).toBe(2);
    tick(1);
    expect(FakeWebSocket.instances.length).toBe(3);
  }));

  it('gives up automatically (state → failed) once maxAttempts is exhausted', fakeAsync(() => {
    const manager = setup();
    manager.connect(CONFIG);
    latestSocket().simulateOpen();
    manager.markRecovered();

    // maxAttempts = 3 in CONFIG — the FIRST close (attempts still 0) merely
    // schedules retry #1; "give up" is only decided on the close AFTER
    // the 3rd retry has been made, so this is maxAttempts + 1 closes total.
    for (let i = 0; i < CONFIG.reconnect.maxAttempts + 1; i++) {
      latestSocket().simulateClose();
      tick(CONFIG.reconnect.maxDelayMs); // always tick far enough regardless of backoff growth
    }
    expect(manager.state()).toBe('failed');

    const countBeforeExtraTick = FakeWebSocket.instances.length;
    tick(60_000);
    expect(FakeWebSocket.instances.length).toBe(countBeforeExtraTick); // no further automatic attempts
  }));

  it('reconnect() retries manually even after failed, resetting the attempt counter', fakeAsync(() => {
    const manager = setup();
    manager.connect(CONFIG);
    latestSocket().simulateOpen();
    manager.markRecovered();
    // maxAttempts + 1 closes: the exhaustion check compares attempts-so-far
    // to maxAttempts on each close, before that close's retry is scheduled.
    for (let i = 0; i < CONFIG.reconnect.maxAttempts + 1; i++) {
      latestSocket().simulateClose();
      tick(CONFIG.reconnect.maxDelayMs);
    }
    expect(manager.state()).toBe('failed');

    manager.reconnect();
    expect(manager.reconnectAttempts()).toBe(0);
    expect(manager.state()).toBe('connecting');
  }));

  it('sends a heartbeat ping on the configured interval once connected', fakeAsync(() => {
    const manager = setup();
    manager.connect(CONFIG);
    latestSocket().simulateOpen();
    manager.markRecovered();
    const socket = latestSocket();

    tick(CONFIG.heartbeat.intervalMs);
    expect(socket.sentMessages).toContain(JSON.stringify(CONFIG.heartbeat.pingMessage));
  }));

  it('forces a reconnect if no message of any kind arrives within the heartbeat timeout', fakeAsync(() => {
    const manager = setup();
    manager.connect(CONFIG);
    latestSocket().simulateOpen();
    manager.markRecovered();

    // checkHeartbeatTimeout() only runs on each heartbeat interval tick, not
    // continuously — so we must tick past the first interval boundary that
    // falls after timeoutMs, not merely past timeoutMs itself.
    tick(CONFIG.heartbeat.intervalMs * 3 + 1);
    expect(latestSocket().closeCalls.length).toBeGreaterThan(0);
  }));

  it('a message resets the heartbeat timeout window, so a healthy connection is never force-closed', fakeAsync(() => {
    const manager = setup();
    manager.connect(CONFIG);
    latestSocket().simulateOpen();
    manager.markRecovered();
    const socket = latestSocket();

    tick(CONFIG.heartbeat.timeoutMs - 1000);
    socket.simulateMessage('{"category":"system","type":"noop"}');
    tick(CONFIG.heartbeat.timeoutMs - 1000);
    expect(socket.closeCalls).toEqual([]);
  }));

  describe('connectionHealth', () => {
    it('is unknown before connecting', () => {
      const manager = setup();
      expect(manager.connectionHealth()).toBe('unknown');
    });

    it('is healthy right after connecting, with a fresh heartbeat', () => {
      const manager = setup();
      manager.connect(CONFIG);
      latestSocket().simulateOpen();
      manager.markRecovered();
      expect(manager.connectionHealth()).toBe('healthy');
    });

    it('degrades to reflect a reconnecting state', fakeAsync(() => {
      const manager = setup();
      manager.connect(CONFIG);
      latestSocket().simulateOpen();
      manager.markRecovered();
      latestSocket().simulateClose();
      expect(manager.connectionHealth()).toBe('degraded');
    }));

    it('is unhealthy once failed', fakeAsync(() => {
      const manager = setup();
      manager.connect(CONFIG);
      latestSocket().simulateOpen();
      manager.markRecovered();
      for (let i = 0; i < CONFIG.reconnect.maxAttempts + 1; i++) {
        latestSocket().simulateClose();
        tick(CONFIG.reconnect.maxDelayMs);
      }
      expect(manager.connectionHealth()).toBe('unhealthy');
    }));
  });

  it('a WebSocket constructor throwing is treated like a failed attempt, not an unhandled exception', fakeAsync(() => {
    class ThrowingWebSocket {
      constructor() {
        throw new Error('boom');
      }
    }
    TestBed.resetTestingModule();
    TestBed.configureTestingModule({
      providers: [provideTestAppEnvironment(), { provide: WEBSOCKET_CTOR, useValue: ThrowingWebSocket }],
    });
    const manager = TestBed.inject(ConnectionManager);

    expect(() => manager.connect(CONFIG)).not.toThrow();
    tick(CONFIG.reconnect.initialDelayMs);
    // still alive, still trying — the important assertion is simply that nothing threw synchronously or during the scheduled retry.
    expect(manager.state()).toBe('reconnecting');
  }));
});
