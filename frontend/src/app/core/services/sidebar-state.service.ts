import { Injectable, computed, inject, signal } from '@angular/core';
import { StorageService } from '@core/services/storage.service';
import { LoggerService } from '@core/services/logger.service';
import { WindowService } from '@core/services/window.service';
import { STORAGE_KEYS } from '@core/constants/storage-keys.constants';

/**
 * Owns every piece of sidebar layout state, as signals — the single
 * source of truth ShellComponent/HeaderComponent/SidebarComponent all
 * read from and act on, instead of state living inside ShellComponent
 * itself (Frontend Step 2's explicit requirement).
 *
 * Desktop and mobile are two independent concerns on purpose: a desktop
 * user's expanded/collapsed choice persists across sessions; a mobile
 * user's sidebar is an overlay that should always start closed
 * regardless of what was last chosen on desktop. `pinned` only has
 * meaning on desktop (a pinned sidebar ignores hover-to-expand — there's
 * no hover-to-expand behavior built yet, but the state exists now so a
 * later interaction doesn't need a signal shape change).
 */
@Injectable({ providedIn: 'root' })
export class SidebarStateService {
  private readonly storage = inject(StorageService);
  private readonly logger = inject(LoggerService);
  private readonly windowService = inject(WindowService);

  readonly expanded = signal(this.storage.get<boolean>(STORAGE_KEYS.sidebarExpanded, true));
  readonly pinned = signal(this.storage.get<boolean>(STORAGE_KEYS.sidebarPinned, false));
  readonly mobileOpen = signal(false);

  readonly collapsed = computed(() => !this.expanded());
  readonly isMobile = this.windowService.isMobile;

  toggleExpanded(): void {
    if (this.isMobile()) {
      this.toggleMobileOpen();
      return;
    }
    const next = !this.expanded();
    this.expanded.set(next);
    this.storage.set(STORAGE_KEYS.sidebarExpanded, next);
    this.logger.info(`SidebarStateService: ${next ? 'expanded' : 'collapsed'}`);
  }

  toggleMobileOpen(): void {
    this.mobileOpen.update((open) => !open);
  }

  closeMobile(): void {
    this.mobileOpen.set(false);
  }

  togglePinned(): void {
    const next = !this.pinned();
    this.pinned.set(next);
    this.storage.set(STORAGE_KEYS.sidebarPinned, next);
    this.logger.info(`SidebarStateService: ${next ? 'pinned' : 'unpinned'}`);
  }
}
