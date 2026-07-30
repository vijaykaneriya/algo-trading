import type { StrategyDefinition } from '@features/strategy-builder/models/strategy-definition.model';

/** A pre-filled `StrategyDefinition` to seed a new strategy from — template only, no execution logic, per the spec's own "Template only. No implementation." instruction. */
export interface StrategyTemplate {
  id: string;
  name: string;
  description: string;
  category: string;
  definition: StrategyDefinition;
}
