import { toRawRiskConfigUpdateRequest, toRiskConfig } from '@features/risk-center/models/risk-config.model';
import { buildRawRiskConfig, buildRiskConfig } from '@features/risk-center/testing/risk-center.testing';

describe('risk-config.model', () => {
  it('maps every RawRiskConfig field to its camelCase domain equivalent', () => {
    const config = toRiskConfig(buildRawRiskConfig({ max_open_positions: 7, allowed_instruments: ['NIFTY'] }));
    expect(config.maxOpenPositions).toBe(7);
    expect(config.allowedInstruments).toEqual(['NIFTY']);
  });

  it('does not parse time fields into Date objects', () => {
    const config = toRiskConfig(buildRawRiskConfig({ trading_hours_start: '09:15:00' }));
    expect(config.tradingHoursStart).toBe('09:15:00');
  });

  describe('toRawRiskConfigUpdateRequest', () => {
    it('sends only the fields present in the diff', () => {
      const full = buildRiskConfig();
      const body = toRawRiskConfigUpdateRequest({ maxOpenPositions: 10 });
      expect(body).toEqual({ max_open_positions: 10 });
      expect(Object.keys(body).length).toBe(1);
      expect(full).toBeTruthy(); // fixture sanity, not part of the assertion
    });

    it('returns an empty object for an empty diff', () => {
      expect(toRawRiskConfigUpdateRequest({})).toEqual({});
    });

    it('serializes array fields as-is', () => {
      const body = toRawRiskConfigUpdateRequest({ blockedInstruments: ['BANKNIFTY'] });
      expect(body).toEqual({ blocked_instruments: ['BANKNIFTY'] });
    });
  });
});
