import { diffRiskConfig } from '@features/risk-center/utils/risk-config-diff.util';
import { buildRiskConfig } from '@features/risk-center/testing/risk-center.testing';

describe('risk-config-diff.util', () => {
  it('returns an empty diff when nothing changed', () => {
    const original = buildRiskConfig();
    const { patch, entries } = diffRiskConfig(original, { ...original });
    expect(patch).toEqual({});
    expect(entries).toEqual([]);
  });

  it('includes only touched fields in the patch, with human-readable before/after', () => {
    const original = buildRiskConfig({ maxOpenPositions: 5, maxDailyLoss: 10000 });
    const edited = { ...original, maxOpenPositions: 8 };
    const { patch, entries } = diffRiskConfig(original, edited);

    expect(patch).toEqual({ maxOpenPositions: 8 });
    expect(entries.length).toBe(1);
    expect(entries[0]).toEqual({ field: 'maxOpenPositions', label: 'Max Open Positions', before: '5', after: '8' });
  });

  it('detects array field changes by value, not reference', () => {
    const original = buildRiskConfig({ allowedInstruments: ['NIFTY'] });
    const same = { ...original, allowedInstruments: ['NIFTY'] };
    expect(diffRiskConfig(original, same).entries).toEqual([]);

    const changed = { ...original, allowedInstruments: ['NIFTY', 'BANKNIFTY'] };
    const { entries } = diffRiskConfig(original, changed);
    expect(entries[0].after).toBe('NIFTY, BANKNIFTY');
  });

  it('formats booleans as Yes/No', () => {
    const original = buildRiskConfig({ intradayOnly: true });
    const edited = { ...original, intradayOnly: false };
    const { entries } = diffRiskConfig(original, edited);
    expect(entries[0].before).toBe('Yes');
    expect(entries[0].after).toBe('No');
  });
});
