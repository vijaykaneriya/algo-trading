import { buildExecutionDetail } from '@features/order-center/testing/order-center.testing';
import { averageExecutionTimeSeconds, averageFillTimeSeconds } from '@features/order-center/utils/order-summary.util';

describe('order-summary.util', () => {
  it('returns null for an empty sample, not NaN', () => {
    expect(averageExecutionTimeSeconds([])).toBeNull();
    expect(averageFillTimeSeconds([])).toBeNull();
  });

  it('skips entries missing a required timestamp rather than treating them as zero', () => {
    const incomplete = buildExecutionDetail({ submittedAt: null });
    expect(averageExecutionTimeSeconds([incomplete])).toBeNull();
  });

  it('computes the mean of completed_at - submitted_at in seconds', () => {
    const a = buildExecutionDetail({ submittedAt: new Date('2026-07-25T10:00:00Z'), completedAt: new Date('2026-07-25T10:00:10Z') });
    const b = buildExecutionDetail({ submittedAt: new Date('2026-07-25T10:00:00Z'), completedAt: new Date('2026-07-25T10:00:20Z') });
    expect(averageExecutionTimeSeconds([a, b])).toBe(15);
  });

  it('computes the mean of completed_at - accepted_at in seconds', () => {
    const a = buildExecutionDetail({ acceptedAt: new Date('2026-07-25T10:00:00Z'), completedAt: new Date('2026-07-25T10:00:04Z') });
    expect(averageFillTimeSeconds([a])).toBe(4);
  });
});
