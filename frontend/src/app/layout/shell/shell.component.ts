import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { RouterOutlet } from '@angular/router';

import { HeaderComponent } from '@layout/header/header.component';
import { SidebarComponent } from '@layout/sidebar/sidebar.component';
import { FooterComponent } from '@layout/footer/footer.component';
import { BreadcrumbComponent } from '@layout/breadcrumb/breadcrumb.component';
import { ToastHostComponent } from '@shared/components/toast-host/toast-host.component';
import { SidebarStateService } from '@core/services/sidebar-state.service';

/**
 * The application shell — composes header/sidebar/footer/breadcrumb/
 * content area around a single <router-outlet>, plus the one global
 * ToastHostComponent mount point. All sidebar layout state
 * (expanded/collapsed/mobileOpen/pinned) lives in SidebarStateService,
 * not here — this component only reads it to decide the mobile backdrop.
 * Routed to as the top-level layout in app.routes.ts; every future
 * feature route renders inside its <router-outlet>.
 */
@Component({
  selector: 'app-shell',
  standalone: true,
  imports: [
    RouterOutlet,
    HeaderComponent,
    SidebarComponent,
    FooterComponent,
    BreadcrumbComponent,
    ToastHostComponent,
  ],
  templateUrl: './shell.component.html',
  styleUrl: './shell.component.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ShellComponent {
  protected readonly sidebar = inject(SidebarStateService);
}
