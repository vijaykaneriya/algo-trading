import { isCancellable, toneForOrderStatus } from '@features/order-center/utils/order-status.util';
import type { OrderStatus } from '@features/dashboard/models/broker.model';

describe('order-status.util', () => {
  const cases: [OrderStatus, boolean][] = [
    ['PENDING', true],
    ['SUBMITTED', true],
    ['OPEN', true],
    ['ACCEPTED', true],
    ['PARTIALLY_FILLED', true],
    ['FILLED', false],
    ['CANCELLED', false],
    ['REJECTED', false],
    ['FAILED', false],
    ['TIMEOUT', false],
  ];

  for (const [status, expected] of cases) {
    it(`isCancellable(${status}) is ${expected}`, () => {
      expect(isCancellable(status)).toBe(expected);
    });
  }

  it('maps every OrderStatus to a tone with no throw', () => {
    for (const [status] of cases) {
      expect(() => toneForOrderStatus(status)).not.toThrow();
    }
  });

  it('maps a terminal failure status to danger', () => {
    expect(toneForOrderStatus('REJECTED')).toBe('danger');
  });

  it('maps FILLED to success', () => {
    expect(toneForOrderStatus('FILLED')).toBe('success');
  });
});
