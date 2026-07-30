import { ChangeDetectionStrategy, Component, input, signal, booleanAttribute } from '@angular/core';
import { RouterLink, RouterLinkActive } from '@angular/router';
import type { NavItem } from '@core/models/nav-item.model';

/**
 * Recursively renders a NavItem tree — used by SidebarComponent, and by
 * itself for any nested `children`. A group (an item with `children`)
 * never navigates on its own click, only expands/collapses; expand state
 * is local, per-group, and NOT persisted (only the sidebar's own
 * expanded/collapsed/pinned state is — see SidebarStateService).
 */
@Component({
  selector: 'app-navigation-menu',
  standalone: true,
  imports: [RouterLink, RouterLinkActive, NavigationMenuComponent],
  templateUrl: './navigation-menu.component.html',
  styleUrl: './navigation-menu.component.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class NavigationMenuComponent {
  readonly items = input.required<NavItem[]>();
  readonly collapsed = input(false, { transform: booleanAttribute });
  readonly depth = input(0);

  private readonly openGroups = signal<ReadonlySet<string>>(new Set());

  protected isGroupOpen(id: string): boolean {
    return this.openGroups().has(id);
  }

  protected toggleGroup(id: string): void {
    this.openGroups.update((current) => {
      const next = new Set(current);
      if (next.has(id)) {
        next.delete(id);
      } else {
        next.add(id);
      }
      return next;
    });
  }
}
