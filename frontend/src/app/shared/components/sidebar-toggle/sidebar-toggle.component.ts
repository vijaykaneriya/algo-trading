import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { SidebarStateService } from '@core/services/sidebar-state.service';

/** Header-region hamburger control — reads/writes SidebarStateService directly, no state of its own. */
@Component({
  selector: 'app-sidebar-toggle',
  standalone: true,
  templateUrl: './sidebar-toggle.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class SidebarToggleComponent {
  protected readonly sidebar = inject(SidebarStateService);
}
