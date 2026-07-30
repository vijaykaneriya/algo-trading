import { toDecision } from '@features/decision-center/models/decision.model';
import type { Decision, RawDecision } from '@features/decision-center/models/decision.model';
import { toExecutionResult } from '@features/decision-center/models/execution-readiness.model';
import type { ExecutionResult, RawExecutionResult } from '@features/decision-center/models/execution-readiness.model';
import { toRiskEvaluation } from '@features/decision-center/models/risk-evaluation.model';
import type { RawRiskDecision, RiskEvaluation } from '@features/decision-center/models/risk-evaluation.model';

/** Fixture builders for tests — every field defaults to a plausible value; pass `overrides` for what a specific test cares about. Raw* builders match what `HttpTestingController.flush()` needs; the plain builders are their mapped domain equivalents, for component-level tests that don't touch HTTP. */

export function buildRawDecision(overrides: Partial<RawDecision> = {}): RawDecision {
  return {
    status: 'APPROVED',
    instrument: 'NIFTY-25JUL26-24000-CE',
    underlying: 'NIFTY',
    expiry: '2026-07-25',
    strike: 24000,
    option_type: 'CE',
    signal_direction: 'BUY_CALL',
    strategy_name: 'Demo',
    decision_timestamp: '2026-07-25T10:00:00Z',
    decision_reasons: ['All decision rules passed'],
    context_score: 70,
    scanner_score: 80,
    confidence_score: 75,
    ...overrides,
  };
}

export function buildDecision(overrides: Partial<Decision> = {}): Decision {
  return { ...toDecision(buildRawDecision()), ...overrides };
}

export function buildRawRiskDecision(overrides: Partial<RawRiskDecision> = {}): RawRiskDecision {
  return {
    allowed: true,
    rule: null,
    reason: null,
    timestamp: '2026-07-25T10:00:02Z',
    status: 'APPROVED',
    rule_results: [{ rule: 'max_open_positions', allowed: true, reason: null }],
    risk_score: 20,
    remaining_daily_loss: 5000,
    remaining_daily_trades: 3,
    remaining_margin: 100000,
    portfolio_exposure_percent: 12.5,
    ...overrides,
  };
}

export function buildRiskEvaluation(overrides: Partial<RiskEvaluation> = {}): RiskEvaluation {
  return { ...toRiskEvaluation(buildRawRiskDecision()), ...overrides };
}

export function buildRawExecutionResult(overrides: Partial<RawExecutionResult> = {}): RawExecutionResult {
  return {
    execution_id: 'exec-1',
    trade_id: 'trade-1',
    broker_order_id: 'broker-1',
    symbol: 'NIFTY-25JUL26-24000-CE',
    side: 'BUY',
    order_type: 'MARKET',
    quantity: 75,
    status: 'FILLED',
    phase: 'COMPLETED',
    average_price: 152.5,
    filled_quantity: 75,
    remaining_quantity: 0,
    submitted_at: '2026-07-25T10:00:05Z',
    accepted_at: '2026-07-25T10:00:06Z',
    completed_at: '2026-07-25T10:00:07Z',
    retry_count: 0,
    broker_messages: [],
    error_message: null,
    rejection_reason: null,
    ...overrides,
  };
}

export function buildExecutionResult(overrides: Partial<ExecutionResult> = {}): ExecutionResult {
  return { ...toExecutionResult(buildRawExecutionResult()), ...overrides };
}
