import { createRuleBlock, emptyStrategyDefinition, reorderBlocks } from '@features/strategy-builder/utils/strategy-definition.util';
import { ENTRY_RULE_CATALOG, findCatalogEntry } from '@features/strategy-builder/constants/rule-catalog.constants';
import type { RuleBlock } from '@features/strategy-builder/models/rule-block.model';

describe('strategy-definition.util', () => {
  describe('emptyStrategyDefinition', () => {
    it('has no rule blocks and paperEnabled defaulted true', () => {
      const definition = emptyStrategyDefinition();
      expect(definition.entryRules.blocks).toEqual([]);
      expect(definition.confirmationRules.blocks).toEqual([]);
      expect(definition.exitRules.blocks).toEqual([]);
      expect(definition.metadata.paperEnabled).toBe(true);
      expect(definition.metadata.liveEnabled).toBe(false);
    });
  });

  describe('createRuleBlock', () => {
    it('builds a block with the catalog entry defaults and appends order', () => {
      const emaCross = findCatalogEntry(ENTRY_RULE_CATALOG, 'EMA_CROSS')!;
      const block = createRuleBlock(emaCross, []);

      expect(block.type).toBe('EMA_CROSS');
      expect(block.enabled).toBe(true);
      expect(block.order).toBe(0);
      expect(block.params['fastPeriod']).toBe(9);
      expect(block.params['slowPeriod']).toBe(21);
      expect(block.id).toBeTruthy();
    });

    it('appends order after existing blocks', () => {
      const emaCross = findCatalogEntry(ENTRY_RULE_CATALOG, 'EMA_CROSS')!;
      const existing: RuleBlock[] = [{ id: 'x', type: 'RSI', enabled: true, order: 0, params: {} }];
      const block = createRuleBlock(emaCross, existing);
      expect(block.order).toBe(1);
    });

    it('generates unique ids for successive blocks', () => {
      const emaCross = findCatalogEntry(ENTRY_RULE_CATALOG, 'EMA_CROSS')!;
      const first = createRuleBlock(emaCross, []);
      const second = createRuleBlock(emaCross, [first]);
      expect(first.id).not.toBe(second.id);
    });
  });

  describe('reorderBlocks', () => {
    it('reindexes order to match array position', () => {
      const blocks: RuleBlock[] = [
        { id: 'a', type: 'RSI', enabled: true, order: 5, params: {} },
        { id: 'b', type: 'MACD', enabled: true, order: 9, params: {} },
      ];
      const reordered = reorderBlocks(blocks);
      expect(reordered[0].order).toBe(0);
      expect(reordered[1].order).toBe(1);
      expect(reordered[0].id).toBe('a');
    });
  });
});
