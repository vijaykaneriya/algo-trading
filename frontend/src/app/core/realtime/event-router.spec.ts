import { TestBed } from '@angular/core/testing';
import { ConnectionManager } from '@core/realtime/connection-manager';
import { EventRouter } from '@core/realtime/event-router';
import { LoggerService } from '@core/services/logger.service';
import { WEBSOCKET_CTOR } from '@core/tokens/websocket.token';
import { FakeWebSocket } from '@core/realtime/testing/fake-websocket';
import { provideTestAppEnvironment } from '@core/testing/app-environment.testing';
import { REALTIME_EVENT_HISTORY_SIZE } from '@core/constants/realtime.constants';
import type { RealtimeEventEnvelope } from '@core/realtime/models/realtime-event.model';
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
  const eventRouter = TestBed.inject(EventRouter);
  const logger = TestBed.inject(LoggerService);
  connectionManager.connect(CONFIG);
  const socket = FakeWebSocket.instances[FakeWebSocket.instances.length - 1];
  socket.simulateOpen();
  return { connectionManager, eventRouter, logger, socket };
}

describe('EventRouter', () => {
  it('starts with no recent events', () => {
    const { eventRouter } = setup();
    expect(eventRouter.recentEvents()).toEqual([]);
  });

  it('parses a valid message into a normalized envelope', () => {
    const { eventRouter, socket } = setup();
    socket.simulateMessage(JSON.stringify({ category: 'market', type: 'tick', payload: { ltp: 100 } }));

    const events = eventRouter.recentEvents();
    expect(events.length).toBe(1);
    expect(events[0].category).toBe('market');
    expect(events[0].type).toBe('tick');
    expect(events[0].payload).toEqual({ ltp: 100 });
    expect(events[0].receivedAt).toBeInstanceOf(Date);
  });

  it('drops non-JSON messages and logs a warning, without adding to recentEvents', () => {
    const { eventRouter, logger, socket } = setup();
    const warnSpy = spyOn(logger, 'warn');

    socket.simulateMessage('not json{{{');

    expect(eventRouter.recentEvents()).toEqual([]);
    expect(warnSpy).toHaveBeenCalled();
  });

  it('drops messages with an unrecognized category (debug-logged, not a warning)', () => {
    const { eventRouter, logger, socket } = setup();
    const warnSpy = spyOn(logger, 'warn');
    const debugSpy = spyOn(logger, 'debug');

    socket.simulateMessage(JSON.stringify({ category: 'pong', type: 'pong' }));

    expect(eventRouter.recentEvents()).toEqual([]);
    expect(debugSpy).toHaveBeenCalled();
    expect(warnSpy).not.toHaveBeenCalled();
  });

  it('drops messages with a valid category but a missing/invalid type', () => {
    const { eventRouter, logger, socket } = setup();
    const warnSpy = spyOn(logger, 'warn');

    socket.simulateMessage(JSON.stringify({ category: 'order', type: '' }));
    socket.simulateMessage(JSON.stringify({ category: 'order' }));

    expect(eventRouter.recentEvents()).toEqual([]);
    expect(warnSpy).toHaveBeenCalledTimes(2);
  });

  it('on(category) only emits events matching that category', () => {
    const { eventRouter, socket } = setup();
    const received: RealtimeEventEnvelope[] = [];
    eventRouter.on('risk').subscribe((envelope) => received.push(envelope));

    socket.simulateMessage(JSON.stringify({ category: 'market', type: 'tick' }));
    socket.simulateMessage(JSON.stringify({ category: 'risk', type: 'breach', payload: { rule: 'max-loss' } }));

    expect(received.length).toBe(1);
    expect(received[0].category).toBe('risk');
    expect(received[0].type).toBe('breach');
  });

  it('on(category) is forward-only — it never replays events emitted before subscribing', () => {
    const { eventRouter, socket } = setup();
    socket.simulateMessage(JSON.stringify({ category: 'system', type: 'startup' }));

    const received: RealtimeEventEnvelope[] = [];
    eventRouter.on('system').subscribe((envelope) => received.push(envelope));

    expect(received.length).toBe(0);
  });

  it('recentEvents is bounded to REALTIME_EVENT_HISTORY_SIZE, dropping the oldest first', () => {
    const { eventRouter, socket } = setup();
    for (let i = 0; i < REALTIME_EVENT_HISTORY_SIZE + 5; i++) {
      socket.simulateMessage(JSON.stringify({ category: 'system', type: `event-${i}` }));
    }

    const events = eventRouter.recentEvents();
    expect(events.length).toBe(REALTIME_EVENT_HISTORY_SIZE);
    expect(events[0].type).toBe('event-5');
    expect(events[events.length - 1].type).toBe(`event-${REALTIME_EVENT_HISTORY_SIZE + 4}`);
  });
});
