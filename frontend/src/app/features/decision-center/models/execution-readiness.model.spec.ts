import { buildRawExecutionResult } from '@features/decision-center/testing/decision.testing';
import { toExecutionResult } from '@features/decision-center/models/execution-readiness.model';

describe('execution-readiness.model', () => {
  it('maps a RawExecutionResult to its camelCase domain equivalent', () => {
    const raw = buildRawExecutionResult({ phase: 'MONITORING', submitted_at: '2026-07-25T10:00:05Z' });
    const result = toExecutionResult(raw);
    expect(result.phase).toBe('MONITORING');
    expect(result.submittedAt).toBeInstanceOf(Date);
  });

  it('maps null timing fields to null, not an Invalid Date', () => {
    const result = toExecutionResult(buildRawExecutionResult({ submitted_at: null, accepted_at: null, completed_at: null }));
    expect(result.submittedAt).toBeNull();
    expect(result.acceptedAt).toBeNull();
    expect(result.completedAt).toBeNull();
  });
});
