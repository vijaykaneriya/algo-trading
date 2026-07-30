import type { StrategyHealth, StrategyStatus } from '@features/strategy/models/strategy.model';

export interface StrategyFilters {
  query: string;
  category: string | null;
  status: StrategyStatus | null;
  health: StrategyHealth | null;
  executionMode: string | null;
}

export const DEFAULT_STRATEGY_FILTERS: StrategyFilters = {
  query: '',
  category: null,
  status: null,
  health: null,
  executionMode: null,
};
