import { Injectable, computed, signal } from '@angular/core';
import type { AuthUser } from '@core/models/auth-user.model';
import type { Role } from '@core/models/role.model';
import type { Permission } from '@core/models/permission.model';

/**
 * The single source of truth for "who is the current user" — every
 * other auth piece (AuthorizationService, SessionService, AuthService,
 * a future profile page) reads the user through this service rather
 * than holding its own copy. Presentation code should prefer the
 * specific computed signals (`displayName`, `roles`, ...) over reading
 * `currentUser()` and destructuring, so a template only re-renders when
 * the field it actually uses changes.
 */
@Injectable({ providedIn: 'root' })
export class UserContextService {
  private readonly user = signal<AuthUser | null>(null);

  readonly currentUser = this.user.asReadonly();
  readonly isAuthenticated = computed(() => this.user() !== null);
  readonly displayName = computed(() => this.user()?.displayName ?? '');
  readonly username = computed(() => this.user()?.username ?? '');
  readonly roles = computed<Role[]>(() => this.user()?.roles ?? []);
  readonly permissions = computed<Permission[]>(() => this.user()?.permissions ?? []);
  readonly preferences = computed<Record<string, unknown>>(() => this.user()?.preferences ?? {});

  setUser(user: AuthUser): void {
    this.user.set(user);
  }

  updatePreferences(patch: Record<string, unknown>): void {
    this.user.update((current) => (current ? { ...current, preferences: { ...current.preferences, ...patch } } : current));
  }

  clear(): void {
    this.user.set(null);
  }
}
