import type { StatusTone } from '@shared/components/status-indicator/status-indicator.component';

export type RiskLevel = 'LOW' | 'MODERATE' | 'ELEVATED' | 'CRITICAL';

/**
 * Bands an already-backend-computed `risk_score` for legibility — same
 * precedent as Decision Center's `ConfidenceBadgeComponent`. Does NOT
 * compare two different numbers against each other (that would cross
 * into risk calculation); it only re-labels one existing number.
 *
 * **Direction is inverted from the name**: per `RiskScorer`'s own
 * docstring, "100 means comfortable headroom everywhere; a LOW score
 * means the account is close to one or more configured caps" — so a
 * HIGH `risk_score` is SAFE (banded 'LOW' risk level) and a LOW
 * `risk_score` is DANGEROUS (banded 'CRITICAL'). Get this backwards and
 * the badge tells an operator the exact opposite of the truth.
 */
export function riskLevelFromScore(score: number): RiskLevel {
  if (score >= 75) return 'LOW';
  if (score >= 50) return 'MODERATE';
  if (score >= 25) return 'ELEVATED';
  return 'CRITICAL';
}

const TONE_BY_LEVEL: Record<RiskLevel, StatusTone> = {
  LOW: 'success',
  MODERATE: 'info',
  ELEVATED: 'warning',
  CRITICAL: 'danger',
};

export function toneForRiskLevel(level: RiskLevel): StatusTone {
  return TONE_BY_LEVEL[level];
}
