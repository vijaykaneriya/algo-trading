import { buildRawDecision } from '@features/decision-center/testing/decision.testing';
import { toDecision, toDecisionConfig, toDecisionKey } from '@features/decision-center/models/decision.model';
import type { RawDecisionConfig } from '@features/decision-center/models/decision.model';

describe('decision.model', () => {
  it('maps a RawDecision to its camelCase domain equivalent', () => {
    const raw = buildRawDecision({ instrument: 'NIFTY-X', confidence_score: 0.42 });
    const decision = toDecision(raw);
    expect(decision.instrument).toBe('NIFTY-X');
    expect(decision.confidenceScore).toBe(0.42);
    expect(decision.decisionTimestamp).toBeInstanceOf(Date);
    expect(decision.expiry).toBeInstanceOf(Date);
  });

  it('maps a null expiry to null, not an Invalid Date', () => {
    const decision = toDecision(buildRawDecision({ expiry: null }));
    expect(decision.expiry).toBeNull();
  });

  it('maps DecisionConfig fields', () => {
    const raw: RawDecisionConfig = {
      min_confidence_score: 0.5,
      cooldown_seconds: 60,
      duplicate_window_seconds: 30,
      allowed_sessions: ['MORNING'],
      max_pending_decisions: 5,
      stale_data_max_age_seconds: 10,
      decision_cache_ttl_seconds: 120,
      history_max_size: 100,
      weight_strategy_confidence: 0.4,
      weight_scanner_score: 0.3,
      weight_context_score: 0.2,
      weight_data_freshness: 0.1,
    };
    const config = toDecisionConfig(raw);
    expect(config.minConfidenceScore).toBe(0.5);
    expect(config.historyMaxSize).toBe(100);
    expect(config.weightDataFreshness).toBe(0.1);
  });

  describe('toDecisionKey', () => {
    it('is a deterministic composite of instrument and timestamp', () => {
      const decision = toDecision(buildRawDecision({ instrument: 'A', decision_timestamp: '2026-07-25T10:00:00Z' }));
      expect(toDecisionKey(decision)).toBe('A::2026-07-25T10:00:00.000Z');
    });

    it('differs for decisions with different instruments or timestamps', () => {
      const a = toDecision(buildRawDecision({ instrument: 'A', decision_timestamp: '2026-07-25T10:00:00Z' }));
      const b = toDecision(buildRawDecision({ instrument: 'B', decision_timestamp: '2026-07-25T10:00:00Z' }));
      const c = toDecision(buildRawDecision({ instrument: 'A', decision_timestamp: '2026-07-25T10:00:01Z' }));
      expect(toDecisionKey(a)).not.toBe(toDecisionKey(b));
      expect(toDecisionKey(a)).not.toBe(toDecisionKey(c));
    });
  });
});
