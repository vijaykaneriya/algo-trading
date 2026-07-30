import { buildWallet } from '@features/risk-center/testing/risk-center.testing';
import { computeMarginUtilization } from '@features/risk-center/utils/risk-margin.util';

describe('risk-margin.util', () => {
  it('computes blocked_margin / net_worth * 100', () => {
    const utilization = computeMarginUtilization(buildWallet({ blocked_margin: 100000, net_worth: 1000000 }));
    expect(utilization.usedMarginPercent).toBe(10);
  });

  it('returns null (not Infinity/NaN) when net worth is zero', () => {
    const utilization = computeMarginUtilization(buildWallet({ net_worth: 0 }));
    expect(utilization.usedMarginPercent).toBeNull();
  });

  it('passes through available/blocked/net worth unchanged', () => {
    const wallet = buildWallet({ available_margin: 5, blocked_margin: 10, net_worth: 100 });
    const utilization = computeMarginUtilization(wallet);
    expect(utilization.availableMargin).toBe(5);
    expect(utilization.blockedMargin).toBe(10);
    expect(utilization.netWorth).toBe(100);
  });
});
