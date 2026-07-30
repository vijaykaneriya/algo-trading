import type { OnDestroy} from '@angular/core';
import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';

import { VersionService } from '@core/services/version.service';
import { SidebarToggleComponent } from '@shared/components/sidebar-toggle/sidebar-toggle.component';
import { ThemeToggleComponent } from '@shared/components/theme-toggle/theme-toggle.component';
import { EnvironmentBadgeComponent } from '@shared/components/environment-badge/environment-badge.component';
import { VersionBadgeComponent } from '@shared/components/version-badge/version-badge.component';
import { UserMenuComponent } from '@shared/components/user-menu/user-menu.component';
import { ConnectionStatusIndicatorComponent } from '@shared/components/connection-status-indicator/connection-status-indicator.component';

/**
 * App shell's top bar. Every interactive piece (sidebar toggle, theme
 * toggle, user menu, connection status) is its own reusable component
 * reading/writing its own service directly — HeaderComponent composes
 * them but owns no layout state itself. Notifications remains a Step 2
 * placeholder (no dropdown content yet); user-menu was that same kind
 * of placeholder until Step 3's AuthService/UserContextService existed
 * for it to read. `ConnectionStatusIndicatorComponent` (Frontend Step 5)
 * is what actually causes `RealtimeService` to be instantiated —
 * Angular root services are lazy, and nothing else in the app injects
 * it yet (no realtime-consuming feature exists as of this step).
 */
@Component({
  selector: 'app-header',
  standalone: true,
  imports: [
    SidebarToggleComponent,
    ThemeToggleComponent,
    EnvironmentBadgeComponent,
    VersionBadgeComponent,
    UserMenuComponent,
    ConnectionStatusIndicatorComponent,
  ],
  templateUrl: './header.component.html',
  // Host defaults to `display: inline`, which would break .app-shell's
  // flex layout (it expects the *inner* .app-shell__header element to be
  // a direct flex child) — `contents` removes the host box from the tree
  // entirely so that inner element participates in the parent's flexbox
  // as if <app-header> weren't there.
  styles: [':host { display: contents; }'],
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class HeaderComponent implements OnDestroy {
  protected readonly version = inject(VersionService);

  protected readonly currentTime = signal(this.formatTime(new Date()));
  private readonly clockIntervalId = setInterval(() => this.currentTime.set(this.formatTime(new Date())), 1000);

  ngOnDestroy(): void {
    clearInterval(this.clockIntervalId);
  }

  private formatTime(date: Date): string {
    return new Intl.DateTimeFormat('en-IN', { hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: true }).format(
      date,
    );
  }
}
