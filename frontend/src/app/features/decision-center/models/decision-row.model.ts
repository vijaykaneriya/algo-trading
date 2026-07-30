import type { Decision } from '@features/decision-center/models/decision.model';
import type { ExecutionResult } from '@features/decision-center/models/execution-readiness.model';
import type { RiskEvaluation } from '@features/decision-center/models/risk-evaluation.model';

/**
 * How a cross-engine match was made — every correlation tab/component
 * must surface this alongside the result, never present a match as
 * authoritative. `'not-attempted'` covers the case where correlation was
 * skipped by design (e.g. Risk is only checked for APPROVED decisions).
 */
export type CorrelationMatchType = 'time-only' | 'symbol-and-window' | 'not-found' | 'not-attempted';

export interface DecisionCorrelation<T> {
  matchType: CorrelationMatchType;
  windowSeconds: number;
  result: T | null;
}

export type TimelineEntryKind = 'decision' | 'risk' | 'execution';

export interface TimelineEntry {
  kind: TimelineEntryKind;
  timestamp: Date;
  label: string;
  matchType: CorrelationMatchType;
  data: Decision | RiskEvaluation | ExecutionResult;
}
