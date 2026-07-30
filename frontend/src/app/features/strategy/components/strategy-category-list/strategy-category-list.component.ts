import { ChangeDetectionStrategy, Component, computed, input, output } from '@angular/core';

import { CardComponent } from '@shared/components/card/card.component';
import { BadgeComponent } from '@shared/components/badge/badge.component';
import { StrategyCardComponent } from '@features/strategy/components/strategy-card/strategy-card.component';
import type { Strategy } from '@features/strategy/models/strategy.model';

export type StrategyGroup = 'all' | 'favorites' | 'active' | 'disabled';

interface CategoryCount {
  category: string;
  count: number;
}

/**
 * Left panel — Strategy Categories, Favorite Strategies, Active
 * Strategies, Disabled Strategies (per the spec's recommended layout).
 * Purely derived from the `strategies` input (already loaded by
 * StrategyService) plus `favoriteNames` (StrategyPreferencesService) —
 * no fetching of its own.
 */
@Component({
  selector: 'app-strategy-category-list',
  standalone: true,
  imports: [CardComponent, BadgeComponent, StrategyCardComponent],
  templateUrl: './strategy-category-list.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class StrategyCategoryListComponent {
  readonly strategies = input<Strategy[]>([]);
  readonly favoriteNames = input<ReadonlySet<string>>(new Set());
  readonly selectedGroup = input<StrategyGroup>('all');
  readonly selectedCategory = input<string | null>(null);
  readonly selectedName = input<string | null>(null);

  readonly groupSelected = output<StrategyGroup>();
  readonly categorySelected = output<string | null>();
  readonly favoriteSelected = output<string>();

  protected readonly categories = computed<CategoryCount[]>(() => {
    const counts = new Map<string, number>();
    for (const s of this.strategies()) {
      counts.set(s.category, (counts.get(s.category) ?? 0) + 1);
    }
    return [...counts.entries()].map(([category, count]) => ({ category, count })).sort((a, b) => a.category.localeCompare(b.category));
  });

  protected readonly activeCount = computed(() => this.strategies().filter((s) => s.status === 'RUNNING').length);
  protected readonly disabledCount = computed(() => this.strategies().filter((s) => s.status === 'DISABLED').length);
  protected readonly totalCount = computed(() => this.strategies().length);

  protected readonly favoriteStrategies = computed(() => {
    const favorites = this.favoriteNames();
    return this.strategies().filter((s) => favorites.has(s.name));
  });
}
