import type { DecisionStatus } from '@features/decision-center/models/decision.model';

/** Toolbar-driven, local-only state — never sent to the backend (`/decision/history` only accepts `limit`). */
export interface DecisionFilters {
  statuses: DecisionStatus[];
  strategyName: string | null;
  underlying: string | null;
  search: string;
}

export function emptyDecisionFilters(): DecisionFilters {
  return { statuses: [], strategyName: null, underlying: null, search: '' };
}
