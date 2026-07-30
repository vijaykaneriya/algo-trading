/**
 * Verified against `backend/src/api/v1/schemas/risk.py`. `RiskDecisionResponse`
 * carries no symbol/instrument/strategy field at all — the Risk Management
 * Engine is a genuinely separate, uncorrelated system. This is exactly why
 * `decision-correlation.util.ts` can only ever match a decision to a risk
 * evaluation by timestamp proximity, never by identity.
 */
export type RiskStatus = 'APPROVED' | 'REJECTED' | 'WAIT';

export interface RawRiskRuleResult {
  rule: string;
  allowed: boolean;
  reason: string | null;
}

export interface RawRiskDecision {
  allowed: boolean;
  rule: string | null;
  reason: string | null;
  timestamp: string;
  status: RiskStatus;
  rule_results: RawRiskRuleResult[];
  risk_score: number;
  remaining_daily_loss: number | null;
  remaining_daily_trades: number | null;
  remaining_margin: number | null;
  portfolio_exposure_percent: number | null;
}

export interface RawRiskHistoryResponse {
  count: number;
  history: RawRiskDecision[];
}

export interface RiskRuleResult {
  rule: string;
  allowed: boolean;
  reason: string | null;
}

export interface RiskEvaluation {
  allowed: boolean;
  rule: string | null;
  reason: string | null;
  timestamp: Date;
  status: RiskStatus;
  ruleResults: RiskRuleResult[];
  /** 0..100, not 0..1 — verified against `RiskScorer.score()`, which returns `... * 100`. */
  riskScore: number;
  remainingDailyLoss: number | null;
  remainingDailyTrades: number | null;
  remainingMargin: number | null;
  portfolioExposurePercent: number | null;
}

export function toRiskEvaluation(raw: RawRiskDecision): RiskEvaluation {
  return {
    allowed: raw.allowed,
    rule: raw.rule,
    reason: raw.reason,
    timestamp: new Date(raw.timestamp),
    status: raw.status,
    ruleResults: raw.rule_results.map((r) => ({ rule: r.rule, allowed: r.allowed, reason: r.reason })),
    riskScore: raw.risk_score,
    remainingDailyLoss: raw.remaining_daily_loss,
    remainingDailyTrades: raw.remaining_daily_trades,
    remainingMargin: raw.remaining_margin,
    portfolioExposurePercent: raw.portfolio_exposure_percent,
  };
}
