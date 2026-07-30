import type { ExecutionDetail } from '@features/order-center/models/execution-detail.model';

/**
 * Pure aggregation over whatever bounded `execution/history` sample is
 * currently loaded — never a lifetime figure, always labeled as
 * "last N tracked executions, in-memory, resets on backend restart".
 * Entries missing either required timestamp are skipped, never
 * treated as zero — an empty/all-skipped sample returns null, not NaN.
 */

/** Mean of completed_at − submitted_at, in seconds. */
export function averageExecutionTimeSeconds(sample: ExecutionDetail[]): number | null {
  return averageDeltaSeconds(sample, (e) => e.submittedAt, (e) => e.completedAt);
}

/** Mean of completed_at − accepted_at ("fill time after acceptance"), in seconds. */
export function averageFillTimeSeconds(sample: ExecutionDetail[]): number | null {
  return averageDeltaSeconds(sample, (e) => e.acceptedAt, (e) => e.completedAt);
}

function averageDeltaSeconds(
  sample: ExecutionDetail[],
  start: (e: ExecutionDetail) => Date | null,
  end: (e: ExecutionDetail) => Date | null,
): number | null {
  const deltas: number[] = [];
  for (const entry of sample) {
    const startAt = start(entry);
    const endAt = end(entry);
    if (!startAt || !endAt) continue;
    deltas.push((endAt.getTime() - startAt.getTime()) / 1000);
  }
  if (deltas.length === 0) return null;
  return deltas.reduce((sum, d) => sum + d, 0) / deltas.length;
}
