/**
 * A controllable stand-in for the browser's `WebSocket`, injected via
 * `WEBSOCKET_CTOR` in tests — mirrors the `FakeWindow`/`FakeWindowService`
 * pattern already established for `WINDOW` across this codebase (Steps
 * 1–4). Every test that constructs a `ConnectionManager`/`RealtimeService`
 * provides `{ provide: WEBSOCKET_CTOR, useValue: FakeWebSocket }` instead
 * of ever opening a real socket.
 */
export class FakeWebSocket {
  static readonly CONNECTING = 0;
  static readonly OPEN = 1;
  static readonly CLOSING = 2;
  static readonly CLOSED = 3;

  /** Every instance ever constructed, in order — tests read `FakeWebSocket.instances.at(-1)` for "the most recent connection attempt." Cleared between tests via `FakeWebSocket.instances = []`. */
  static instances: FakeWebSocket[] = [];

  readyState = FakeWebSocket.CONNECTING;
  readonly sentMessages: string[] = [];
  readonly closeCalls: { code?: number; reason?: string }[] = [];

  onopen: (() => void) | null = null;
  onmessage: ((event: MessageEvent<string>) => void) | null = null;
  onerror: ((event: Event) => void) | null = null;
  onclose: ((event: CloseEvent) => void) | null = null;

  constructor(readonly url: string) {
    FakeWebSocket.instances.push(this);
  }

  send(data: string): void {
    this.sentMessages.push(data);
  }

  close(code?: number, reason?: string): void {
    this.closeCalls.push({ code, reason });
    // A real WebSocket fires onclose asynchronously on its own — tests
    // call simulateClose() explicitly instead of this method faking that,
    // so a test controls exactly when ConnectionManager reacts.
  }

  simulateOpen(): void {
    this.readyState = FakeWebSocket.OPEN;
    this.onopen?.();
  }

  simulateMessage(data: string): void {
    this.onmessage?.({ data } as MessageEvent<string>);
  }

  simulateError(): void {
    this.onerror?.(new Event('error'));
  }

  simulateClose(code = 1006, reason = ''): void {
    this.readyState = FakeWebSocket.CLOSED;
    this.onclose?.({ code, reason } as CloseEvent);
  }
}
