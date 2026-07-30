import { toRiskLimitsSnapshot } from '@features/risk-center/models/risk-limits.model';
import { RAW_RISK_LIMITS_NULL, buildRawRiskLimits } from '@features/risk-center/testing/risk-center.testing';

describe('risk-limits.model', () => {
  it('maps a real RawRiskLimits response to a snapshot', () => {
    const snapshot = toRiskLimitsSnapshot(buildRawRiskLimits({ portfolio_exposure_percent: 42 }));
    expect(snapshot).not.toBeNull();
    expect(snapshot?.portfolioExposurePercent).toBe(42);
    expect(snapshot?.snapshotTimestamp).toBeInstanceOf(Date);
  });

  it('returns null for the {"limits": null} response — the real shape returned before any validate() call has ever run', () => {
    const snapshot = toRiskLimitsSnapshot(RAW_RISK_LIMITS_NULL);
    expect(snapshot).toBeNull();
  });

  it('maps a null snapshot_timestamp to null, not an Invalid Date', () => {
    const snapshot = toRiskLimitsSnapshot(buildRawRiskLimits({ snapshot_timestamp: null }));
    expect(snapshot?.snapshotTimestamp).toBeNull();
  });
});
