import { buildDecision } from '@features/decision-center/testing/decision.testing';
import { toCsv } from '@features/decision-center/utils/decision-export.util';

describe('decision-export.util', () => {
  it('produces a header row plus one row per decision', () => {
    const rows = [buildDecision({ instrument: 'A' }), buildDecision({ instrument: 'B' })];
    const csv = toCsv(rows);
    const lines = csv.split('\n');
    expect(lines.length).toBe(3);
    expect(lines[0]).toContain('Instrument');
    expect(lines[1]).toContain('A');
    expect(lines[2]).toContain('B');
  });

  it('escapes commas and quotes in cell values', () => {
    const rows = [buildDecision({ decisionReasons: ['contains, a comma', 'and "quotes"'] })];
    const csv = toCsv(rows);
    expect(csv).toContain('"contains, a comma; and ""quotes"""');
  });

  it('returns just a header row for an empty list', () => {
    const csv = toCsv([]);
    expect(csv.split('\n').length).toBe(1);
  });
});
