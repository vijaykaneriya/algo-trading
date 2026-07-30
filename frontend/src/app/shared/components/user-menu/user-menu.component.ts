import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { AuthService } from '@core/auth/auth.service';
import { ClickOutsideDirective } from '@shared/directives/click-outside.directive';

/**
 * Header-region user menu — the header's Step 2 placeholder button
 * ("no authentication yet, future step") becomes this now that one
 * exists. Reads AuthService only (never TokenService/UserContextService
 * directly, matching "components don't access tokens directly") and is
 * the one place `AuthService.logout()` is called from the UI today.
 * Hand-rolled open/close state + ClickOutsideDirective rather than
 * Bootstrap's JS dropdown component, matching this app's established
 * convention (NavigationMenuComponent's group expand/collapse,
 * SidebarStateService) of driving all interactive UI through Angular
 * signals, not Bootstrap's own JS bundle (never included in this app).
 */
@Component({
  selector: 'app-user-menu',
  standalone: true,
  imports: [ClickOutsideDirective],
  templateUrl: './user-menu.component.html',
  styleUrl: './user-menu.component.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class UserMenuComponent {
  private readonly auth = inject(AuthService);

  protected readonly displayName = computed(() => this.auth.currentUser()?.displayName ?? '');
  protected readonly username = computed(() => this.auth.currentUser()?.username ?? '');
  protected readonly open = signal(false);

  protected toggle(): void {
    this.open.update((isOpen) => !isOpen);
  }

  protected close(): void {
    this.open.set(false);
  }

  protected logout(): void {
    this.close();
    this.auth.logout();
  }
}
