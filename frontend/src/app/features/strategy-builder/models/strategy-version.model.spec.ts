import { toStrategyVersion } from '@features/strategy-builder/models/strategy-version.model';
import { buildRawStrategyVersion } from '@features/strategy-builder/testing/strategy-builder.testing';

describe('strategy-version.model mappers', () => {
  it('maps snake_case fields and parses the timestamp', () => {
    const raw = buildRawStrategyVersion();
    const version = toStrategyVersion(raw);

    expect(version.strategyId).toBe(raw.strategy_id);
    expect(version.builderStatusAtSnapshot).toBe(raw.builder_status_at_snapshot);
    expect(version.changeNote).toBe(raw.change_note);
    expect(version.createdBy).toBe(raw.created_by);
    expect(version.createdAt).toEqual(new Date(raw.created_at));
    expect(version.definitionSnapshot.entryRules.blocks[0].type).toBe('EMA_CROSS');
  });
});
