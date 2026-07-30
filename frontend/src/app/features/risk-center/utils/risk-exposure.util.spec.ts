import { buildBrokerPosition } from '@features/risk-center/testing/risk-center.testing';
import { aggregateExposure } from '@features/risk-center/utils/risk-exposure.util';

describe('risk-exposure.util', () => {
  it('returns a zeroed aggregate for an empty position list, not NaN', () => {
    const aggregate = aggregateExposure([]);
    expect(aggregate.totalNotional).toBe(0);
    expect(aggregate.positionCount).toBe(0);
    expect(aggregate.byInstrument).toEqual([]);
  });

  it('computes notional as current_price * quantity, matching the backend formula', () => {
    const aggregate = aggregateExposure([buildBrokerPosition({ current_price: 100, quantity: 75 })]);
    expect(aggregate.totalNotional).toBe(7500);
  });

  it('aggregates positions sharing the same instrument/strategy/underlying', () => {
    const positions = [
      buildBrokerPosition({ symbol: 'NIFTY-25JUL26-24000-CE', strategy_name: 'Demo', current_price: 100, quantity: 75 }),
      buildBrokerPosition({ symbol: 'NIFTY-25JUL26-24000-CE', strategy_name: 'Demo', current_price: 50, quantity: 75 }),
      buildBrokerPosition({ symbol: 'BANKNIFTY-25JUL26-50000-PE', strategy_name: 'Other', current_price: 200, quantity: 25 }),
    ];
    const aggregate = aggregateExposure(positions);

    expect(aggregate.totalNotional).toBe(100 * 75 + 50 * 75 + 200 * 25);
    expect(aggregate.positionCount).toBe(3);

    const niftyInstrument = aggregate.byInstrument.find((i) => i.symbol === 'NIFTY-25JUL26-24000-CE');
    expect(niftyInstrument?.positionCount).toBe(2);
    expect(niftyInstrument?.notional).toBe(100 * 75 + 50 * 75);

    const demoStrategy = aggregate.byStrategy.find((s) => s.strategyName === 'Demo');
    expect(demoStrategy?.positionCount).toBe(2);

    const niftyUnderlying = aggregate.byUnderlying.find((u) => u.underlying === 'NIFTY');
    const bankniftyUnderlying = aggregate.byUnderlying.find((u) => u.underlying === 'BANKNIFTY');
    expect(niftyUnderlying?.positionCount).toBe(2);
    expect(bankniftyUnderlying?.positionCount).toBe(1);
  });
});
