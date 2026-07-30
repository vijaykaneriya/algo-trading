import type { Decision } from '@features/decision-center/models/decision.model';
import type { DecisionCorrelation } from '@features/decision-center/models/decision-row.model';
import type { ExecutionResult } from '@features/decision-center/models/execution-readiness.model';
import type { RiskEvaluation } from '@features/decision-center/models/risk-evaluation.model';

/**
 * Best-effort, time-window matching between independently-real, entirely
 * uncorrelated backend systems — there is no shared ID anywhere linking a
 * Decision to the Risk check or Execution result it produced (see this
 * feature's README "Known data gaps"). These functions exist to power a
 * *disclosed, best-effort* Risk Evaluation / Execution Readiness / Timeline
 * view — never present a match from here as authoritative.
 *
 * Only `APPROVED` decisions are ever eligible for a match: a rejected/
 * wait/hold decision has no reason to have triggered a downstream risk
 * check or execution attempt.
 */
export function findRiskCorrelation(
  decision: Decision,
  riskHistory: RiskEvaluation[],
  windowSeconds: number,
): DecisionCorrelation<RiskEvaluation> {
  if (decision.status !== 'APPROVED') {
    return { matchType: 'not-attempted', windowSeconds, result: null };
  }

  const decisionMs = decision.decisionTimestamp.getTime();
  const windowMs = windowSeconds * 1000;

  let nearest: RiskEvaluation | null = null;
  let nearestDeltaMs = Infinity;
  for (const risk of riskHistory) {
    const deltaMs = Math.abs(risk.timestamp.getTime() - decisionMs);
    if (deltaMs <= windowMs && deltaMs < nearestDeltaMs) {
      nearest = risk;
      nearestDeltaMs = deltaMs;
    }
  }

  return nearest
    ? { matchType: 'time-only', windowSeconds, result: nearest }
    : { matchType: 'not-found', windowSeconds, result: null };
}

export function findExecutionCorrelation(
  decision: Decision,
  executionHistory: ExecutionResult[],
  windowSeconds: number,
): DecisionCorrelation<ExecutionResult> {
  if (decision.status !== 'APPROVED') {
    return { matchType: 'not-attempted', windowSeconds, result: null };
  }

  const decisionMs = decision.decisionTimestamp.getTime();
  const windowEndMs = decisionMs + windowSeconds * 1000;

  let earliest: ExecutionResult | null = null;
  let earliestSubmittedMs = Infinity;
  for (const execution of executionHistory) {
    if (execution.symbol !== decision.instrument || execution.submittedAt === null) {
      continue;
    }
    const submittedMs = execution.submittedAt.getTime();
    if (submittedMs >= decisionMs && submittedMs <= windowEndMs && submittedMs < earliestSubmittedMs) {
      earliest = execution;
      earliestSubmittedMs = submittedMs;
    }
  }

  return earliest
    ? { matchType: 'symbol-and-window', windowSeconds, result: earliest }
    : { matchType: 'not-found', windowSeconds, result: null };
}
