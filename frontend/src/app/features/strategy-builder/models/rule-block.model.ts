/**
 * Matches `backend/src/api/v1/schemas/strategy_builder.py::RuleBlockSchema`
 * field-for-field — every key here is already a valid single-word
 * identifier, so unlike `StrategyDefinition` below there is no
 * snake_case/camelCase split to make; one shared shape for wire and
 * domain use.
 */
export interface RuleBlock {
  id: string;
  type: string;
  enabled: boolean;
  order: number;
  params: Record<string, unknown>;
}

export type RuleCombinator = 'AND' | 'OR';

export interface RuleSection {
  operator: RuleCombinator;
  blocks: RuleBlock[];
}

/** Exit rules have no AND/OR combinator — every configured exit rule applies independently (matches the backend schema). */
export interface ExitRulesSection {
  blocks: RuleBlock[];
}
