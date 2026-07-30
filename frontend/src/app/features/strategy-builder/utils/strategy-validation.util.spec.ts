import { validateStrategyDefinitionLocally } from '@features/strategy-builder/utils/strategy-validation.util';
import { emptyStrategyDefinition } from '@features/strategy-builder/utils/strategy-definition.util';
import type { StrategyDefinition } from '@features/strategy-builder/models/strategy-definition.model';
import type { RuleBlock } from '@features/strategy-builder/models/rule-block.model';

function block(overrides: Partial<RuleBlock> = {}): RuleBlock {
  return { id: 'b1', type: 'EMA_CROSS', enabled: true, order: 0, params: { fast: 9 }, ...overrides };
}

function validDefinition(): StrategyDefinition {
  const definition = emptyStrategyDefinition();
  definition.entryRules.blocks = [block({ id: 'entry-1' })];
  definition.exitRules.blocks = [block({ id: 'exit-1', type: 'FIXED_TARGET', params: { percent: 2 } })];
  return definition;
}

describe('validateStrategyDefinitionLocally', () => {
  it('is valid with at least one entry and one exit rule', () => {
    const result = validateStrategyDefinitionLocally(validDefinition());
    expect(result.valid).toBe(true);
    expect(result.errors).toEqual([]);
  });

  it('errors when there is no entry rule', () => {
    const definition = validDefinition();
    definition.entryRules.blocks = [];
    const result = validateStrategyDefinitionLocally(definition);
    expect(result.valid).toBe(false);
    expect(result.errors.some((e) => e.includes('Entry Rule'))).toBe(true);
  });

  it('errors when there is no exit rule', () => {
    const definition = validDefinition();
    definition.exitRules.blocks = [];
    const result = validateStrategyDefinitionLocally(definition);
    expect(result.valid).toBe(false);
    expect(result.errors.some((e) => e.includes('Exit Rule'))).toBe(true);
  });

  it('warns on duplicate blocks but stays valid', () => {
    const definition = validDefinition();
    definition.entryRules.blocks.push(block({ id: 'entry-2' })); // same type+params as entry-1
    const result = validateStrategyDefinitionLocally(definition);
    expect(result.valid).toBe(true);
    expect(result.warnings.some((w) => w.includes('Duplicate'))).toBe(true);
  });

  it('errors when a block is missing a type', () => {
    const definition = validDefinition();
    definition.entryRules.blocks.push(block({ id: 'entry-3', type: '' }));
    const result = validateStrategyDefinitionLocally(definition);
    expect(result.valid).toBe(false);
  });
});
