import { Injectable, computed, inject, signal } from '@angular/core';
import { Subject } from 'rxjs';

import { WEBSOCKET_CTOR } from '@core/tokens/websocket.token';
import { LoggerService } from '@core/services/logger.service';
import type { ConnectionHealth, ConnectionState } from '@core/realtime/models/connection-state.model';
import type { RealtimeConfig } from '@core/realtime/models/realtime-config.model';

/**
 * Owns exactly one raw `WebSocket` and everything about its lifecycle:
 * opening, closing, automatic reconnect with exponential backoff, and
 * heartbeat-based liveness detection. Nothing above `RealtimeService`
 * (see that file) is meant to inject this directly — matching
 * `AuthService`'s "orchestrator, not duplicate state" relationship with
 * `TokenService`/`SessionService` from Frontend Step 3.
 *
 * `SubscriptionManager` injects this too (the spec's own
 * `ConnectionManager → SubscriptionManager` layering) to resend active
 * subscriptions once a (re)connect succeeds — see `markRecovered()`.
 *
 * Heartbeat liveness deliberately does NOT require a specific pong
 * reply shape: ANY inbound message resets the liveness clock (see
 * `handleMessage`). The real backend's exact heartbeat-response format
 * isn't known yet (no WebSocket endpoint exists at all — see this
 * feature's README), so requiring an exact pong match would risk
 * flagging a perfectly healthy connection as dead just because the
 * assumed format didn't match. `heartbeat.pingMessage` is what's sent;
 * detecting a *specific* pong is a one-line change in `handleMessage`
 * once the real contract is known.
 */
@Injectable({ providedIn: 'root' })
export class ConnectionManager {
  private readonly webSocketCtor = inject(WEBSOCKET_CTOR);
  private readonly logger = inject(LoggerService);

  private socket: WebSocket | null = null;
  private config: RealtimeConfig | null = null;
  private manualClose = false;

  private reconnectTimer: ReturnType<typeof setTimeout> | null = null;
  private heartbeatTimer: ReturnType<typeof setInterval> | null = null;
  private connectionTimeoutTimer: ReturnType<typeof setTimeout> | null = null;

  private readonly _state = signal<ConnectionState>('disconnected');
  readonly state = this._state.asReadonly();

  private readonly _lastHeartbeatAt = signal<Date | null>(null);
  readonly lastHeartbeatAt = this._lastHeartbeatAt.asReadonly();

  private readonly _reconnectAttempts = signal(0);
  readonly reconnectAttempts = this._reconnectAttempts.asReadonly();

  readonly connectionHealth = computed<ConnectionHealth>(() => {
    const state = this._state();
    if (state === 'connected' || state === 'recovering') {
      const last = this._lastHeartbeatAt();
      const heartbeatConfig = this.config?.heartbeat;
      if (!last || !heartbeatConfig?.enabled) {
        return 'healthy';
      }
      const ageMs = Date.now() - last.getTime();
      if (ageMs > heartbeatConfig.timeoutMs) {
        return 'unhealthy';
      }
      if (ageMs > heartbeatConfig.intervalMs * 1.5) {
        return 'degraded';
      }
      return 'healthy';
    }
    if (state === 'reconnecting') {
      return 'degraded';
    }
    if (state === 'failed') {
      return 'unhealthy';
    }
    return 'unknown';
  });

  /** Every inbound message, raw — `EventRouter` is the one subscriber that parses/dispatches these; nothing else should. */
  private readonly messages = new Subject<MessageEvent<string>>();
  readonly onMessage = this.messages.asObservable();

  connect(config: RealtimeConfig): void {
    this.config = config;
    this.manualClose = false;
    this._reconnectAttempts.set(0);
    this.openSocket();
  }

  /** A deliberate, user/app-initiated close — never triggers automatic reconnect. */
  disconnect(): void {
    this.manualClose = true;
    this.clearReconnectTimer();
    this.clearHeartbeatTimer();
    this.clearConnectionTimeoutTimer();
    if (this.socket) {
      this._state.set('closing');
      this.socket.close(1000, 'client disconnect');
    } else if (this._state() !== 'disconnected') {
      // Only 'closed' if something was actually open/attempted before —
      // a disconnect() call while nothing has ever connected (e.g. the
      // auth-driven effect's first evaluation on an unauthenticated app
      // boot) should leave the true "never attempted" signal alone.
      this._state.set('closed');
    }
  }

  /** Manual reconnect — works even from `failed` (resets the attempt counter, unlike the automatic path which gives up permanently). */
  reconnect(): void {
    if (!this.config) {
      this.logger.warn('ConnectionManager: reconnect() called before any connect() — ignored');
      return;
    }
    this.clearReconnectTimer();
    this.manualClose = false;
    this._reconnectAttempts.set(0);
    this.openSocket();
  }

  send(data: string): void {
    if (this.socket?.readyState === this.webSocketCtor.OPEN) {
      this.socket.send(data);
    } else {
      this.logger.warn('ConnectionManager: send() called while not connected — message dropped');
    }
  }

  /** Called by SubscriptionManager once it has resent every active subscription after a (re)connect — flips `recovering` → `connected`. A no-op from any other state. */
  markRecovered(): void {
    if (this._state() === 'recovering') {
      this._state.set('connected');
    }
  }

  private openSocket(): void {
    if (!this.config) {
      return;
    }
    const attempt = this._reconnectAttempts();
    this._state.set(attempt > 0 ? 'reconnecting' : 'connecting');
    this.logger.info(`ConnectionManager: connecting${attempt > 0 ? ` (attempt ${attempt + 1})` : ''}`);

    let socket: WebSocket;
    try {
      socket = new this.webSocketCtor(this.config.url);
    } catch (error) {
      this.logger.warn('ConnectionManager: failed to construct WebSocket', error);
      this.scheduleReconnect();
      return;
    }
    this.socket = socket;

    this.connectionTimeoutTimer = setTimeout(() => {
      this.logger.warn('ConnectionManager: connection attempt timed out');
      socket.close();
    }, this.config.connectionTimeoutMs);

    socket.onopen = () => this.handleOpen();
    socket.onmessage = (event: MessageEvent<string>) => this.handleMessage(event);
    socket.onerror = (event: Event) => this.handleError(event);
    socket.onclose = (event: CloseEvent) => this.handleClose(event);
  }

  private handleOpen(): void {
    this.clearConnectionTimeoutTimer();
    this.logger.info('ConnectionManager: connection open');
    this._lastHeartbeatAt.set(new Date());
    // Not 'connected' yet — SubscriptionManager still needs to resend
    // active subscriptions; it calls markRecovered() once done, even if
    // there were zero subscriptions to resend (see that class).
    this._state.set('recovering');
    this.startHeartbeat();
  }

  private handleMessage(event: MessageEvent<string>): void {
    this._lastHeartbeatAt.set(new Date());
    this.messages.next(event);
  }

  private handleError(event: Event): void {
    // The browser's error Event carries no useful detail (by design —
    // see the WebSocket spec); onclose (which always follows) is where
    // the real diagnostic (code/reason) is — this is logged for
    // visibility only, not acted on.
    this.logger.warn('ConnectionManager: socket error', event);
  }

  private handleClose(event: CloseEvent): void {
    this.clearHeartbeatTimer();
    this.clearConnectionTimeoutTimer();
    this.socket = null;

    if (this.manualClose) {
      this._state.set('closed');
      this.logger.info('ConnectionManager: connection closed (manual)');
      return;
    }

    this.logger.warn(`ConnectionManager: connection closed unexpectedly (code ${event.code})`);
    this.scheduleReconnect();
  }

  private scheduleReconnect(): void {
    const reconnectConfig = this.config?.reconnect;
    if (!reconnectConfig?.enabled) {
      this._state.set('failed');
      return;
    }

    const attempts = this._reconnectAttempts();
    if (reconnectConfig.maxAttempts > 0 && attempts >= reconnectConfig.maxAttempts) {
      this._state.set('failed');
      this.logger.warn('ConnectionManager: max reconnect attempts reached — giving up automatically (call reconnect() to retry manually)');
      return;
    }

    this._state.set('reconnecting');
    const delay = Math.min(
      reconnectConfig.initialDelayMs * Math.pow(reconnectConfig.backoffMultiplier, attempts),
      reconnectConfig.maxDelayMs,
    );
    this.logger.info(`ConnectionManager: reconnecting in ${delay}ms (attempt ${attempts + 1})`);
    this.reconnectTimer = setTimeout(() => {
      this._reconnectAttempts.update((n) => n + 1);
      this.openSocket();
    }, delay);
  }

  private startHeartbeat(): void {
    const heartbeatConfig = this.config?.heartbeat;
    if (!heartbeatConfig?.enabled) {
      return;
    }
    this.heartbeatTimer = setInterval(() => {
      this.send(JSON.stringify(heartbeatConfig.pingMessage));
      this.checkHeartbeatTimeout();
    }, heartbeatConfig.intervalMs);
  }

  private checkHeartbeatTimeout(): void {
    const last = this._lastHeartbeatAt();
    const heartbeatConfig = this.config?.heartbeat;
    if (!last || !heartbeatConfig) {
      return;
    }
    const ageMs = Date.now() - last.getTime();
    if (ageMs > heartbeatConfig.timeoutMs) {
      this.logger.warn('ConnectionManager: heartbeat timeout — forcing reconnect');
      this.socket?.close();
    }
  }

  private clearReconnectTimer(): void {
    if (this.reconnectTimer !== null) {
      clearTimeout(this.reconnectTimer);
      this.reconnectTimer = null;
    }
  }

  private clearHeartbeatTimer(): void {
    if (this.heartbeatTimer !== null) {
      clearInterval(this.heartbeatTimer);
      this.heartbeatTimer = null;
    }
  }

  private clearConnectionTimeoutTimer(): void {
    if (this.connectionTimeoutTimer !== null) {
      clearTimeout(this.connectionTimeoutTimer);
      this.connectionTimeoutTimer = null;
    }
  }
}
