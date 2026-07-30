import type { ElementRef} from '@angular/core';
import { ChangeDetectionStrategy, Component, effect, inject, viewChild } from '@angular/core';

import { SidebarStateService } from '@core/services/sidebar-state.service';
import { NavigationMenuService } from '@core/services/navigation-menu.service';
import { NavigationMenuComponent } from '@shared/components/navigation-menu/navigation-menu.component';

/**
 * App shell's side navigation. Reads layout state from
 * SidebarStateService and menu data from NavigationMenuService directly
 * — nothing is passed in via @Input, so a future feature module only
 * needs to call NavigationMenuService.registerMany() to appear here,
 * with zero change to this component.
 *
 * Focus management: opening the mobile overlay moves focus into the nav
 * (it's otherwise off-screen from a keyboard/screen-reader user's
 * perspective until they tab all the way past the header) — the `#nav`
 * element itself is the target since the menu tree's first real link
 * isn't guaranteed to exist (an empty NavigationMenuService.menu()).
 * Desktop expand/collapse never steals focus — the sidebar stays
 * visible and in the tab order either way, just narrower.
 */
@Component({
  selector: 'app-sidebar',
  standalone: true,
  imports: [NavigationMenuComponent],
  templateUrl: './sidebar.component.html',
  styleUrl: './sidebar.component.scss',
  // See header.component.ts's identical comment — .app-shell__sidebar needs
  // to be a direct flex child of .app-shell__body.
  styles: [':host { display: contents; }'],
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class SidebarComponent {
  protected readonly sidebar = inject(SidebarStateService);
  protected readonly navigation = inject(NavigationMenuService);

  private readonly navElement = viewChild<ElementRef<HTMLElement>>('nav');
  private wasMobileOpen = false;

  constructor() {
    effect(() => {
      const isOpen = this.sidebar.isMobile() && this.sidebar.mobileOpen();
      if (isOpen && !this.wasMobileOpen) {
        this.navElement()?.nativeElement.focus();
      }
      this.wasMobileOpen = isOpen;
    });
  }
}
