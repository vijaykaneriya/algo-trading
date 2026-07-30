/**
 * Every category `EventRouter` dispatches by. Matches the spec's own
 * list exactly — this union is the one place a future feature module's
 * category name needs to match against (`realtime.on('risk')`, etc.).
 */
export type RealtimeEventCategory =
  | 'market'
  | 'trade'
  | 'order'
  | 'risk'
  | 'strategy'
  | 'broker'
  | 'system'
  | 'notification';

const KNOWN_CATEGORIES: readonly RealtimeEventCategory[] = [
  'market',
  'trade',
  'order',
  'risk',
  'strategy',
  'broker',
  'system',
  'notification',
];

export function isRealtimeEventCategory(value: unknown): value is RealtimeEventCategory {
  return typeof value === 'string' && (KNOWN_CATEGORIES as readonly string[]).includes(value);
}

/**
 * The normalized shape every inbound message becomes, regardless of
 * what the raw wire payload looked like — the one thing a component
 * ever reads, matching "components subscribe through services rather
 * than parsing raw messages." `payload` stays `unknown`: this
 * foundation has no business-domain knowledge of what a "trade event"
 * or "risk event" actually contains — a future feature module narrows
 * it with its own type guard, the same way `AuthUser` narrows
 * `RawAuthUser` today.
 */
export interface RealtimeEventEnvelope {
  category: RealtimeEventCategory;
  type: string;
  payload: unknown;
  receivedAt: Date;
}

/**
 * The wire shape `EventRouter.parse()` expects to find inside an
 * inbound `MessageEvent.data` JSON string — documented, not assumed to
 * be exactly what a future real backend sends (see EventRouter's own
 * docstring on how this stays a one-function change to adapt).
 */
export interface RawRealtimeMessage {
  category?: string;
  type?: string;
  payload?: unknown;
}
