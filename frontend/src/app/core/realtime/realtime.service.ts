import { Injectable, computed, effect, inject, signal } from '@angular/core';
import type { Observable } from 'rxjs';

import { AuthService } from '@core/auth/auth.service';
import { TokenService } from '@core/auth/token.service';
import { ConfigurationService } from '@core/services/configuration.service';
import { LoggerService } from '@core/services/logger.service';
import { ConnectionManager } from '@core/realtime/connection-manager';
import { SubscriptionManager } from '@core/realtime/subscription-manager';
import { EventRouter } from '@core/realtime/event-router';
import { buildSocketUrl, mergeRealtimeConfig } from '@core/realtime/realtime-config.util';
import type { RealtimeConfigOverrides } from '@core/realtime/models/realtime-config.model';
import type { RealtimeEventCategory, RealtimeEventEnvelope } from '@core/realtime/models/realtime-event.model';

/**
 * The **only** thing any feature module should ever inject for realtime
 * data — "Future modules must never open their own WebSocket
 * connections" (spec) is enforced by this being the one public façade
 * over `ConnectionManager`/`SubscriptionManager`/`EventRouter`, exactly
 * as `AuthService` is the one façade over `TokenService`/`SessionService`/
 * `UserContextService` (Frontend Step 3). Every signal below is a
 * *re-export* of a signal one of those three owns, not a copy — there is
 * exactly one place each fact lives.
 *
 * **Connects and disconnects itself**, tied to `AuthService.isAuthenticated()`
 * — no feature needs to remember to call `connect()`; logging in opens
 * the one shared connection, logging out closes it. This only actually
 * happens once something injects `RealtimeService` for the first time
 * (Angular root services are lazy) — `ConnectionStatusIndicatorComponent`
 * mounted in `HeaderComponent` is that trigger (see this feature's
 * README's "Why does anything inject this at all" note).
 *
 * **No backend WebSocket endpoint exists yet** (verified — see the Gap
 * Analysis this step opened with). `connect()` is genuinely wired and
 * will genuinely attempt a connection, fail, and retry with backoff
 * against today's backend — the same "real code, honestly failing
 * against a not-yet-built endpoint" pattern this project used for
 * `AuthService.login()` before Backend Step 15 added the real route.
 */
@Injectable({ providedIn: 'root' })
export class RealtimeService {
  private readonly connectionManager = inject(ConnectionManager);
  private readonly subscriptionManager = inject(SubscriptionManager);
  private readonly eventRouter = inject(EventRouter);
  private readonly authService = inject(AuthService);
  private readonly tokenService = inject(TokenService);
  private readonly configuration = inject(ConfigurationService);
  private readonly logger = inject(LoggerService);

  readonly connectionState = this.connectionManager.state;
  readonly connectionHealth = this.connectionManager.connectionHealth;
  readonly lastHeartbeatAt = this.connectionManager.lastHeartbeatAt;
  readonly reconnectAttempts = this.connectionManager.reconnectAttempts;
  readonly subscribedChannels = this.subscriptionManager.subscribedChannels;
  readonly incomingEvents = this.eventRouter.recentEvents;

  readonly isConnected = computed(() => this.connectionState() === 'connected');

  private readonly _notificationCount = signal(0);
  /** Count of unseen `'notification'`-category events — foundation only, per spec ("prepare reusable interfaces, do not build a notification center yet"); a future notification center calls `resetNotificationCount()` when the operator opens it. */
  readonly notificationCount = this._notificationCount.asReadonly();

  private configOverride: RealtimeConfigOverrides | undefined;

  constructor() {
    this.eventRouter.on('notification').subscribe(() => this._notificationCount.update((n) => n + 1));

    effect(() => {
      if (this.authService.isAuthenticated()) {
        this.connect();
      } else {
        this.disconnect();
      }
    });
  }

  /**
   * Opens the shared connection. Safe to call when already connected/
   * connecting (a no-op isn't enforced here — `ConnectionManager.connect()`
   * always (re)starts cleanly — but the auth-driven `effect()` above is
   * the only caller in normal operation; a feature module should not
   * need to call this itself).
   */
  connect(configOverride?: RealtimeConfigOverrides): void {
    const token = this.tokenService.getAccessToken();
    if (!token) {
      this.logger.warn('RealtimeService: connect() called without an access token — skipped');
      return;
    }
    if (configOverride) {
      this.configOverride = configOverride;
    }
    const url = buildSocketUrl(this.configuration.wsBaseUrl, token);
    this.connectionManager.connect(mergeRealtimeConfig(url, this.configOverride));
  }

  disconnect(): void {
    this.connectionManager.disconnect();
  }

  /** Manual reconnect — works even after automatic retries have given up (`connectionState() === 'failed'`). What `ReconnectButtonComponent` calls. */
  reconnect(): void {
    this.connectionManager.reconnect();
  }

  subscribe(topic: string, channel?: string): void {
    this.subscriptionManager.subscribe(topic, channel);
  }

  unsubscribe(topic: string, channel?: string): void {
    this.subscriptionManager.unsubscribe(topic, channel);
  }

  /** A stream of every future event in `category` — see EventRouter.on()'s own docstring. This, not raw message parsing, is how a feature module consumes realtime data. */
  on(category: RealtimeEventCategory): Observable<RealtimeEventEnvelope> {
    return this.eventRouter.on(category);
  }

  resetNotificationCount(): void {
    this._notificationCount.set(0);
  }
}
