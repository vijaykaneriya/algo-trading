import { buildExecutionDetail, buildOrder } from '@features/order-center/testing/order-center.testing';
import { findByBrokerOrderId } from '@features/order-center/utils/order-execution-correlation.util';

describe('order-execution-correlation.util', () => {
  it('matches on an exact broker_order_id', () => {
    const order = buildOrder({ brokerOrderId: 'BRK-1' });
    const match = buildExecutionDetail({ brokerOrderId: 'BRK-1' });
    const other = buildExecutionDetail({ brokerOrderId: 'BRK-2' });

    const result = findByBrokerOrderId(order, [other, match]);
    expect(result.matchType).toBe('exact-broker-order-id');
    expect(result.detail).toBe(match);
  });

  it('returns not-found when no execution shares the broker_order_id', () => {
    const order = buildOrder({ brokerOrderId: 'BRK-1' });
    const result = findByBrokerOrderId(order, [buildExecutionDetail({ brokerOrderId: 'BRK-2' })]);
    expect(result.matchType).toBe('not-found');
    expect(result.detail).toBeNull();
  });

  it('returns not-found for an empty execution list', () => {
    const result = findByBrokerOrderId(buildOrder(), []);
    expect(result.matchType).toBe('not-found');
  });
});
