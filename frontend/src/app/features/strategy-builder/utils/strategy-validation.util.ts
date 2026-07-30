import type { StrategyDefinition } from '@features/strategy-builder/models/strategy-definition.model';
import type { RuleBlock } from '@features/strategy-builder/models/rule-block.model';
import type { StrategyValidationResult } from '@features/strategy-builder/models/strategy-validation.model';

/**
 * Client-side structural pre-check — mirrors
 * `backend/src/services/strategy_registry_service.py::validate_definition()`
 * exactly (same checks, same messages) so the Validation Panel can give
 * instant feedback while editing. Explicitly NOT authoritative: only
 * `POST /strategies/{name}/validate` actually sets `builder_status`, and
 * the backend re-runs its own copy of this same logic — this function
 * exists purely for responsiveness, never as a substitute for that call.
 */
export function validateStrategyDefinitionLocally(definition: StrategyDefinition): StrategyValidationResult {
  const errors: string[] = [];
  const warnings: string[] = [];

  function checkSection(blocks: RuleBlock[], label: string): void {
    const seen = new Set<string>();
    for (const block of blocks) {
      if (!block.type) {
        errors.push(`A rule block in ${label} is missing a type.`);
        continue;
      }
      const dedupKey = `${block.type}:${JSON.stringify(block.params ?? {})}`;
      if (seen.has(dedupKey)) {
        warnings.push(`Duplicate rule '${block.type}' in ${label}.`);
      }
      seen.add(dedupKey);
    }
  }

  checkSection(definition.entryRules.blocks, 'Entry Rules');
  checkSection(definition.confirmationRules.blocks, 'Confirmation Rules');
  checkSection(definition.exitRules.blocks, 'Exit Rules');

  if (definition.entryRules.blocks.length === 0) errors.push('At least one Entry Rule is required.');
  if (definition.exitRules.blocks.length === 0) errors.push('At least one Exit Rule is required.');

  return { valid: errors.length === 0, errors, warnings };
}
