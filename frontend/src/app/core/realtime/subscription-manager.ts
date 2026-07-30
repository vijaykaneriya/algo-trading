import { Injectable, computed, effect, inject, signal } from '@angular/core';

import { LoggerService } from '@core/services/logger.service';
import { ConnectionManager } from '@core/realtime/connection-manager';
import type { Subscription } from '@core/realtime/models/subscription.model';
import { subscriptionKey } from '@core/realtime/models/subscription.model';

/**
 * Tracks which topics/channels the app currently wants live data for,
 * and is the one thing that ever sends a `subscribe`/`unsubscribe`
 * message over the wire. Reference-counted: two features calling
 * `subscribe('market:NIFTY')` share one wire subscription — the
 * `unsubscribe` message only actually sends once the last subscriber
 * calls `unsubscribe()` (spec: "avoid duplicate subscriptions").
 *
 * Automatically resubscribes to everything the moment `ConnectionManager`
 * reports `'recovering'` (a fresh open or a reconnect — both need every
 * active subscription resent, since the backend has no memory of a
 * previous socket's subscriptions once it's gone) — this is what makes
 * "resubscribe after reconnect" automatic instead of something every
 * feature module has to remember to redo itself.
 */
@Injectable({ providedIn: 'root' })
export class SubscriptionManager {
  private readonly connectionManager = inject(ConnectionManager);
  private readonly logger = inject(LoggerService);

  private readonly _subscriptions = signal<ReadonlyMap<string, Subscription>>(new Map());

  /** Every currently-active subscription key (`topic` or `topic:channel`) — the spec's `SubscribedChannels` signal. */
  readonly subscribedChannels = computed(() => Array.from(this._subscriptions().keys()));

  constructor() {
    effect(() => {
      if (this.connectionManager.state() === 'recovering') {
        this.resubscribeAll();
      }
    });
  }

  subscribe(topic: string, channel?: string): void {
    const key = subscriptionKey(topic, channel);
    const existing = this._subscriptions().get(key);

    if (existing) {
      this.setSubscription(key, { ...existing, subscriberCount: existing.subscriberCount + 1 });
      return;
    }

    this.setSubscription(key, { topic, channel, subscriberCount: 1 });
    this.sendSubscribe(topic, channel);
  }

  unsubscribe(topic: string, channel?: string): void {
    const key = subscriptionKey(topic, channel);
    const existing = this._subscriptions().get(key);
    if (!existing) {
      return;
    }

    if (existing.subscriberCount > 1) {
      this.setSubscription(key, { ...existing, subscriberCount: existing.subscriberCount - 1 });
      return;
    }

    this._subscriptions.update((map) => {
      const next = new Map(map);
      next.delete(key);
      return next;
    });
    this.sendUnsubscribe(topic, channel);
  }

  private resubscribeAll(): void {
    const subs = this._subscriptions();
    if (subs.size > 0) {
      this.logger.info(`SubscriptionManager: resubscribing to ${subs.size} channel(s)`);
      for (const sub of subs.values()) {
        this.sendSubscribe(sub.topic, sub.channel);
      }
    }
    this.connectionManager.markRecovered();
  }

  private sendSubscribe(topic: string, channel?: string): void {
    this.logger.info(`SubscriptionManager: subscribing to '${subscriptionKey(topic, channel)}'`);
    this.connectionManager.send(JSON.stringify({ type: 'subscribe', topic, channel }));
  }

  private sendUnsubscribe(topic: string, channel?: string): void {
    this.logger.info(`SubscriptionManager: unsubscribing from '${subscriptionKey(topic, channel)}'`);
    this.connectionManager.send(JSON.stringify({ type: 'unsubscribe', topic, channel }));
  }

  private setSubscription(key: string, subscription: Subscription): void {
    this._subscriptions.update((map) => {
      const next = new Map(map);
      next.set(key, subscription);
      return next;
    });
  }
}
