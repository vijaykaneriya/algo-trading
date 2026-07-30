import type { OnInit } from '@angular/core';
import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';

import { PageContainerComponent } from '@shared/components/page-container/page-container.component';
import { ErrorStateComponent } from '@shared/components/error-state/error-state.component';

import { StrategyService } from '@features/strategy/services/strategy.service';
import { StrategyPreferencesService } from '@features/strategy/services/strategy-preferences.service';
import { StrategyToolbarComponent } from '@features/strategy/components/strategy-toolbar/strategy-toolbar.component';
import type { StrategyGroup } from '@features/strategy/components/strategy-category-list/strategy-category-list.component';
import { StrategyCategoryListComponent } from '@features/strategy/components/strategy-category-list/strategy-category-list.component';
import { StrategyTableComponent } from '@features/strategy/components/strategy-table/strategy-table.component';
import { StrategyDetailPanelComponent } from '@features/strategy/components/strategy-detail-panel/strategy-detail-panel.component';
import type { StrategyConfigPatch } from '@features/strategy/models/strategy.model';
import type { StrategyFilters } from '@features/strategy/models/strategy-filters.model';

/**
 * The Strategy Management page — see class-level docs on StrategyService
 * (route-scoped: fetching/mutations/realtime) and
 * StrategyPreferencesService (root: favorites/recent searches/filters).
 * This component holds no business logic of its own: it derives the
 * filtered/grouped strategy list as a computed signal and forwards every
 * user action to the right service, matching MarketWatchComponent's own
 * composition pattern.
 */
@Component({
  selector: 'app-strategy',
  standalone: true,
  imports: [
    PageContainerComponent,
    ErrorStateComponent,
    StrategyToolbarComponent,
    StrategyCategoryListComponent,
    StrategyTableComponent,
    StrategyDetailPanelComponent,
  ],
  providers: [StrategyService],
  templateUrl: './strategy.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class StrategyComponent implements OnInit {
  protected readonly strategyService = inject(StrategyService);
  protected readonly preferences = inject(StrategyPreferencesService);

  protected readonly selectedGroup = signal<StrategyGroup>('all');
  protected readonly selectedCategory = signal<string | null>(null);

  protected readonly filteredStrategies = computed(() => {
    const group = this.selectedGroup();
    const category = this.selectedCategory();
    const filters = this.preferences.filters();
    const favorites = this.preferences.favoriteNames();
    const query = filters.query.trim().toLowerCase();

    return this.strategyService.strategies().filter((s) => {
      if (group === 'active' && s.status !== 'RUNNING') return false;
      if (group === 'disabled' && s.status !== 'DISABLED') return false;
      if (group === 'favorites' && !favorites.has(s.name)) return false;
      if (category && s.category !== category) return false;
      if (filters.status && s.status !== filters.status) return false;
      if (filters.health && s.health !== filters.health) return false;
      if (filters.executionMode && s.config.executionMode !== filters.executionMode) return false;
      if (query) {
        const haystack = `${s.name} ${s.category} ${s.owner ?? ''} ${s.version}`.toLowerCase();
        if (!haystack.includes(query)) return false;
      }
      return true;
    });
  });

  ngOnInit(): void {
    this.strategyService.refresh();
  }

  protected onRefresh(): void {
    this.strategyService.refresh();
  }

  protected onGroupSelected(group: StrategyGroup): void {
    this.selectedGroup.set(group);
  }

  protected onCategorySelected(category: string | null): void {
    this.selectedCategory.set(category);
  }

  protected onRowSelected(name: string): void {
    this.strategyService.select(name);
  }

  protected onFavoriteToggled(name: string): void {
    this.preferences.toggleFavorite(name);
  }

  protected onFiltersChanged(filters: StrategyFilters): void {
    this.preferences.setFilters(filters);
  }

  protected onSearchRecorded(query: string): void {
    this.preferences.recordSearch(query);
  }

  protected onEnable(name: string): void {
    this.strategyService.enable(name);
  }

  protected onDisable(name: string): void {
    this.strategyService.disable(name);
  }

  protected onPause(name: string): void {
    this.strategyService.pause(name);
  }

  protected onResume(name: string): void {
    this.strategyService.resume(name);
  }

  protected onSelectedEnable(): void {
    const name = this.strategyService.selectedName();
    if (name) this.strategyService.enable(name);
  }

  protected onSelectedDisable(): void {
    const name = this.strategyService.selectedName();
    if (name) this.strategyService.disable(name);
  }

  protected onSelectedPause(): void {
    const name = this.strategyService.selectedName();
    if (name) this.strategyService.pause(name);
  }

  protected onSelectedResume(): void {
    const name = this.strategyService.selectedName();
    if (name) this.strategyService.resume(name);
  }

  protected onConfigSaved(patch: StrategyConfigPatch): void {
    const name = this.strategyService.selectedName();
    if (!name) return;
    this.strategyService.updateConfig(name, patch).subscribe();
  }
}
