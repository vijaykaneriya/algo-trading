import { Injectable, inject, signal } from '@angular/core';
import type { Observable } from 'rxjs';
import { Subject, filter } from 'rxjs';

import { LoggerService } from '@core/services/logger.service';
import { REALTIME_EVENT_HISTORY_SIZE } from '@core/constants/realtime.constants';
import { ConnectionManager } from '@core/realtime/connection-manager';
import type { RealtimeEventCategory, RealtimeEventEnvelope, RawRealtimeMessage } from '@core/realtime/models/realtime-event.model';
import { isRealtimeEventCategory } from '@core/realtime/models/realtime-event.model';

/**
 * Centralized event routing — the one place a raw inbound WebSocket
 * message is parsed and validated before anything else ever sees it
 * (spec: "components should subscribe through services rather than
 * parsing raw messages"). A message that isn't valid JSON, or is valid
 * JSON without a recognized `category`/`type`, is logged and dropped —
 * it never reaches a consumer as a half-formed event (spec: "validate
 * incoming message formats", "never crash the application because of
 * communication failures").
 *
 * Exposes both a signal (`recentEvents`, a bounded history — for a
 * future "recent activity" display, or just inspecting current state)
 * and per-category Observables (`on(category)` — for a feature that
 * wants to *react* to every new event of one kind, which a signal's
 * "just the latest value" shape can't express).
 */
@Injectable({ providedIn: 'root' })
export class EventRouter {
  private readonly connectionManager = inject(ConnectionManager);
  private readonly logger = inject(LoggerService);

  private readonly _recentEvents = signal<RealtimeEventEnvelope[]>([]);
  readonly recentEvents = this._recentEvents.asReadonly();

  private readonly events = new Subject<RealtimeEventEnvelope>();

  constructor() {
    this.connectionManager.onMessage.subscribe((event) => this.handleMessage(event));
  }

  /** A stream of every future event in `category` — nothing retroactive; read `recentEvents()` for history. */
  on(category: RealtimeEventCategory): Observable<RealtimeEventEnvelope> {
    return this.events.pipe(filter((envelope) => envelope.category === category));
  }

  private handleMessage(event: MessageEvent<string>): void {
    const envelope = this.parse(event.data);
    if (!envelope) {
      return;
    }
    this._recentEvents.update((list) => {
      const next = [...list, envelope];
      return next.length > REALTIME_EVENT_HISTORY_SIZE ? next.slice(next.length - REALTIME_EVENT_HISTORY_SIZE) : next;
    });
    this.events.next(envelope);
  }

  private parse(data: string): RealtimeEventEnvelope | null {
    let raw: RawRealtimeMessage;
    try {
      raw = JSON.parse(data) as RawRealtimeMessage;
    } catch {
      // Deliberately no payload in this log — "avoid logging excessive
      // message payloads" — a truncated preview is enough to spot a
      // pattern without dumping potentially large/sensitive data.
      this.logger.warn(`EventRouter: received malformed (non-JSON) message (${data.length} chars) — dropped`);
      return null;
    }

    if (!isRealtimeEventCategory(raw.category)) {
      // debug, not warn: this is also how an unrecognized heartbeat
      // reply (e.g. a future backend's own {"type":"pong"}) looks —
      // routine, not alarming. See ConnectionManager's docstring on why
      // heartbeat liveness doesn't require matching a specific pong shape.
      this.logger.debug(`EventRouter: ignoring message with unrecognized category '${String(raw.category)}'`);
      return null;
    }
    if (typeof raw.type !== 'string' || raw.type.length === 0) {
      this.logger.warn(`EventRouter: dropping '${raw.category}' message with a missing/invalid type`);
      return null;
    }

    return { category: raw.category, type: raw.type, payload: raw.payload, receivedAt: new Date() };
  }
}
