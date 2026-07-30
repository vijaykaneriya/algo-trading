import type { OnDestroy } from '@angular/core';
import { Injectable, computed, inject, signal } from '@angular/core';
import { WINDOW } from '@core/tokens/window.token';
import { AUTH_CONSTANTS } from '@core/constants/auth.constants';

const ACTIVITY_EVENTS = ['mousedown', 'keydown', 'touchstart', 'scroll'] as const;

/**
 * FOUNDATION ONLY — tracks user activity and exposes `isIdle`/
 * `isIdleWarning` as real, working signals, but nothing subscribes to
 * them to force a logout. That decision (whether idle timeout is even
 * wanted, and what "idle" should mean for a trading session where a
 * user might be watching charts without touching the keyboard) belongs
 * to a real product/backend requirement this step doesn't have — see
 * AUTH_CONSTANTS.idleTimeoutMs's docstring. A future feature wires an
 * `effect(() => { if (idleSession.isIdle()) authService.logout(); })`
 * once that requirement exists; this service doesn't change when it does.
 */
@Injectable({ providedIn: 'root' })
export class IdleSessionService implements OnDestroy {
  private readonly window = inject(WINDOW);

  private readonly lastActivityAt = signal(Date.now());
  private readonly now = signal(Date.now());
  private readonly tickId: ReturnType<typeof setInterval>;
  private readonly listener = () => this.lastActivityAt.set(Date.now());

  readonly idleForMs = computed(() => this.now() - this.lastActivityAt());
  readonly isIdleWarning = computed(() => this.idleForMs() >= AUTH_CONSTANTS.idleTimeoutMs - AUTH_CONSTANTS.idleWarningMs);
  readonly isIdle = computed(() => this.idleForMs() >= AUTH_CONSTANTS.idleTimeoutMs);

  constructor() {
    for (const event of ACTIVITY_EVENTS) {
      this.window.addEventListener(event, this.listener, { passive: true });
    }
    this.tickId = setInterval(() => this.now.set(Date.now()), 1000);
  }

  recordActivity(): void {
    this.lastActivityAt.set(Date.now());
  }

  ngOnDestroy(): void {
    for (const event of ACTIVITY_EVENTS) {
      this.window.removeEventListener(event, this.listener);
    }
    clearInterval(this.tickId);
  }
}
