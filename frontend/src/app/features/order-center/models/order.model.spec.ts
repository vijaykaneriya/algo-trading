import { toOrder } from '@features/order-center/models/order.model';
import { buildRawOrder } from '@features/order-center/testing/order-center.testing';

describe('order.model', () => {
  it('maps every RawOrder field to its camelCase domain equivalent', () => {
    const order = toOrder(buildRawOrder({ id: '42', broker_order_id: 'BRK-42', symbol: 'X' }));
    expect(order.id).toBe('42');
    expect(order.brokerOrderId).toBe('BRK-42');
    expect(order.symbol).toBe('X');
    expect(order.placedAt).toBeInstanceOf(Date);
  });

  it('passes through a null filled_price as null', () => {
    const order = toOrder(buildRawOrder({ filled_price: null }));
    expect(order.filledPrice).toBeNull();
  });
});
