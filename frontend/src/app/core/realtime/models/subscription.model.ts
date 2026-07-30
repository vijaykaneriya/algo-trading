/**
 * One entry `SubscriptionManager` tracks. `channel` is optional —
 * "topic-based" subscriptions (spec) need only a topic; "channel-based"
 * ones scope a topic to a channel (e.g. topic `'quotes'`, channel
 * `'NIFTY'`) without needing a second, parallel subscription mechanism.
 * `subscriberCount` is what makes duplicate `subscribe()` calls for the
 * same topic/channel safe and cheap (spec: "avoid duplicate
 * subscriptions") — two features subscribing to the same topic share
 * one wire subscription; unsubscribing only actually sends the
 * unsubscribe message once the last subscriber calls `unsubscribe()`.
 */
export interface Subscription {
  topic: string;
  channel?: string;
  subscriberCount: number;
}

/** `Subscription.topic` + `Subscription.channel` combined into the one string SubscriptionManager keys its internal map by — kept as a named function so the "how do two subscriptions collide" rule lives in exactly one place. */
export function subscriptionKey(topic: string, channel?: string): string {
  return channel ? `${topic}:${channel}` : topic;
}
