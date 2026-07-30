import { toExecutionDetail } from '@features/order-center/models/execution-detail.model';
import { buildRawExecutionDetail } from '@features/order-center/testing/order-center.testing';

describe('execution-detail.model', () => {
  it('maps every RawExecutionDetail field to its camelCase domain equivalent', () => {
    const detail = toExecutionDetail(buildRawExecutionDetail({ trade_id: 'trade-9', phase: 'MONITORING' }));
    expect(detail.tradeId).toBe('trade-9');
    expect(detail.phase).toBe('MONITORING');
    expect(detail.submittedAt).toBeInstanceOf(Date);
  });

  it('maps null timestamps to null, not an Invalid Date', () => {
    const detail = toExecutionDetail(buildRawExecutionDetail({ submitted_at: null, accepted_at: null, completed_at: null }));
    expect(detail.submittedAt).toBeNull();
    expect(detail.acceptedAt).toBeNull();
    expect(detail.completedAt).toBeNull();
  });

  it('maps a null trade_id as null (not yet correlated / unavailable)', () => {
    const detail = toExecutionDetail(buildRawExecutionDetail({ trade_id: null }));
    expect(detail.tradeId).toBeNull();
  });
});
