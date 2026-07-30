/**
 * Verified against `backend/src/api/v1/schemas/decision.py`. Unlike
 * `Strategy`, a decision has no `id` field at all — the backend keeps
 * decisions in a bounded, in-memory `deque` (`DecisionCache`), not a
 * database row, so there is nothing to key one. `toDecisionKey()` below
 * is the composite identity this whole feature uses instead wherever a
 * "selected row" needs a stable key (table selection, the detail dialog,
 * correlation lookups).
 */
export type DecisionStatus = 'APPROVED' | 'REJECTED' | 'WAIT' | 'HOLD';
export type SignalDirection = 'BUY_CALL' | 'BUY_PUT' | 'HOLD';
export type OptionType = 'CE' | 'PE';

export interface RawDecision {
  status: DecisionStatus;
  instrument: string;
  underlying: string;
  expiry: string | null;
  strike: number | null;
  option_type: OptionType | null;
  signal_direction: SignalDirection;
  strategy_name: string;
  decision_timestamp: string;
  decision_reasons: string[];
  context_score: number | null;
  scanner_score: number | null;
  confidence_score: number;
}

export interface RawDecisionCurrentResponse {
  decision: RawDecision | null;
}

export interface RawDecisionHistoryResponse {
  count: number;
  history: RawDecision[];
}

export interface RawDecisionConfig {
  min_confidence_score: number;
  cooldown_seconds: number;
  duplicate_window_seconds: number;
  allowed_sessions: string[];
  max_pending_decisions: number;
  stale_data_max_age_seconds: number;
  decision_cache_ttl_seconds: number;
  history_max_size: number;
  weight_strategy_confidence: number;
  weight_scanner_score: number;
  weight_context_score: number;
  weight_data_freshness: number;
}

export interface Decision {
  status: DecisionStatus;
  instrument: string;
  underlying: string;
  expiry: Date | null;
  strike: number | null;
  optionType: OptionType | null;
  signalDirection: SignalDirection;
  strategyName: string;
  decisionTimestamp: Date;
  /**
   * Always exactly one string in practice — `DecisionPipeline.run()`
   * short-circuits on the first failing rule, and an approval gets a
   * single fixed `"All decision rules passed"` entry. There is no
   * matched/rejected/missing-conditions breakdown to show; do not build
   * UI that assumes this array ever has more than one meaningful entry.
   */
  decisionReasons: string[];
  /** 0..100, not 0..1 — verified against `ConfidenceScorer.score()`/`ContextScorer`, which both return a `*100` weighted average. */
  contextScore: number | null;
  /** 0..100, not 0..1 — verified against `CandidateScorer`/`confidence_scorer.py`'s `/100` normalization of this same field. */
  scannerScore: number | null;
  /** 0..100, not 0..1 — verified against `ConfidenceScorer.score()`, which returns `... * 100`. */
  confidenceScore: number;
}

/** Read-only in this pass — no patch-back mapper, config editing is out of scope (see plan). */
export interface DecisionConfig {
  /** 0..100, not 0..1 — `core/config.py`'s `decision_min_confidence_score` defaults to `60.0`. */
  minConfidenceScore: number;
  cooldownSeconds: number;
  duplicateWindowSeconds: number;
  allowedSessions: string[];
  maxPendingDecisions: number;
  staleDataMaxAgeSeconds: number;
  decisionCacheTtlSeconds: number;
  historyMaxSize: number;
  /** Raw multipliers in a weighted average (default `1.0` each per `core/config.py`) — NOT percentages/fractions, don't need to sum to any total. Render as plain numbers, never through a percentage pipe. */
  weightStrategyConfidence: number;
  weightScannerScore: number;
  weightContextScore: number;
  weightDataFreshness: number;
}

export function toDecision(raw: RawDecision): Decision {
  return {
    status: raw.status,
    instrument: raw.instrument,
    underlying: raw.underlying,
    expiry: raw.expiry ? new Date(raw.expiry) : null,
    strike: raw.strike,
    optionType: raw.option_type,
    signalDirection: raw.signal_direction,
    strategyName: raw.strategy_name,
    decisionTimestamp: new Date(raw.decision_timestamp),
    decisionReasons: raw.decision_reasons,
    contextScore: raw.context_score,
    scannerScore: raw.scanner_score,
    confidenceScore: raw.confidence_score,
  };
}

export function toDecisionConfig(raw: RawDecisionConfig): DecisionConfig {
  return {
    minConfidenceScore: raw.min_confidence_score,
    cooldownSeconds: raw.cooldown_seconds,
    duplicateWindowSeconds: raw.duplicate_window_seconds,
    allowedSessions: raw.allowed_sessions,
    maxPendingDecisions: raw.max_pending_decisions,
    staleDataMaxAgeSeconds: raw.stale_data_max_age_seconds,
    decisionCacheTtlSeconds: raw.decision_cache_ttl_seconds,
    historyMaxSize: raw.history_max_size,
    weightStrategyConfidence: raw.weight_strategy_confidence,
    weightScannerScore: raw.weight_scanner_score,
    weightContextScore: raw.weight_context_score,
    weightDataFreshness: raw.weight_data_freshness,
  };
}

/**
 * Composite identity for a decision: `instrument::decisionTimestamp`.
 * Accepted risk: two decisions for the same instrument in the same
 * millisecond would collide — there is no better key available from the
 * backend today (see class doc above).
 */
export function toDecisionKey(decision: Decision): string {
  return `${decision.instrument}::${decision.decisionTimestamp.toISOString()}`;
}
