import type { RuleBlock } from '@features/strategy-builder/models/rule-block.model';
import type { RuleCatalogEntry } from '@features/strategy-builder/constants/rule-catalog.constants';
import type { StrategyDefinition } from '@features/strategy-builder/models/strategy-definition.model';

export function emptyStrategyDefinition(): StrategyDefinition {
  return {
    metadata: {
      author: null,
      tags: [],
      supportedExchanges: [],
      supportedProducts: [],
      supportedTimeframes: [],
      paperEnabled: true,
      liveEnabled: false,
      priority: 0,
    },
    marketSelection: {
      exchange: null,
      segment: null,
      instrumentType: null,
      symbol: null,
      watchlist: null,
      scannerSource: null,
      tradingSession: null,
      allowedDays: [],
      marketContext: null,
      underlyingType: null,
      underlying: null,
      tradingInstrument: null,
      optionDirection: null,
      strikeSelection: null,
      strikeCustomOffset: null,
      expirySelection: null,
      expiryCustomDate: null,
    },
    entryRules: { operator: 'AND', blocks: [] },
    confirmationRules: { operator: 'AND', blocks: [] },
    exitRules: { blocks: [] },
  };
}

/** Builds a new block from a catalog entry — params default from the catalog's own `defaultValue`s, `order` appended to the end of the given section. */
export function createRuleBlock(entry: RuleCatalogEntry, existingBlocks: RuleBlock[]): RuleBlock {
  const params: Record<string, unknown> = {};
  for (const field of entry.params) params[field.key] = field.defaultValue;
  return {
    id: crypto.randomUUID(),
    type: entry.type,
    enabled: true,
    order: existingBlocks.length,
    params,
  };
}

/** Reindexes `order` to match array position — call after any reorder/delete so `order` never drifts from the actual sequence. */
export function reorderBlocks(blocks: RuleBlock[]): RuleBlock[] {
  return blocks.map((block, index) => ({ ...block, order: index }));
}
