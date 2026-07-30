import { toneForStrategyHealth, toneForStrategyStatus } from '@features/strategy/utils/strategy-status.util';

describe('strategy-status.util', () => {
  it('maps every StrategyStatus to a tone', () => {
    expect(toneForStrategyStatus('RUNNING')).toBe('success');
    expect(toneForStrategyStatus('PAUSED')).toBe('warning');
    expect(toneForStrategyStatus('WAITING')).toBe('info');
    expect(toneForStrategyStatus('INITIALIZING')).toBe('info');
    expect(toneForStrategyStatus('DISABLED')).toBe('neutral');
  });

  it('maps every StrategyHealth to a tone', () => {
    expect(toneForStrategyHealth('HEALTHY')).toBe('success');
    expect(toneForStrategyHealth('WARNING')).toBe('warning');
    expect(toneForStrategyHealth('ERROR')).toBe('danger');
    expect(toneForStrategyHealth('OFFLINE')).toBe('neutral');
  });
});
