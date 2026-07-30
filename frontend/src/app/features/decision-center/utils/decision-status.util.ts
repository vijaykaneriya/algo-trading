import type { StatusTone } from '@shared/components/status-indicator/status-indicator.component';
import type { DecisionStatus } from '@features/decision-center/models/decision.model';

/** Matches `strategy-status.util.ts`'s convention: no raw enum reaches a template without going through a tone function first. */
const TONE_BY_STATUS: Record<DecisionStatus, StatusTone> = {
  APPROVED: 'success',
  REJECTED: 'danger',
  WAIT: 'info',
  HOLD: 'neutral',
};

export function toneForDecisionStatus(status: DecisionStatus): StatusTone {
  return TONE_BY_STATUS[status];
}

/** Confidence score is a plain 0..100 float from `DecisionResultResponse.confidence_score` (verified against `ConfidenceScorer.score()`, which multiplies its weighted average by 100) — bands are a presentation-only convenience, not a backend concept. */
export function toneForConfidenceScore(score: number): StatusTone {
  if (score >= 75) return 'success';
  if (score >= 50) return 'warning';
  return 'danger';
}
