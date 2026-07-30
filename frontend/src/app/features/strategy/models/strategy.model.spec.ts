import {
  isConfigUpdatedPayload,
  isRawStrategyPayload,
  toRawConfigPatch,
  toStrategy,
  toStrategyConfig,
  toStrategySignal,
  toStrategyStatistics,
} from '@features/strategy/models/strategy.model';
import type { RawStrategy, RawStrategySignal, RawStrategyStatistics } from '@features/strategy/models/strategy.model';

const RAW_STRATEGY: RawStrategy = {
  id: 'abc-123',
  name: 'Demo',
  description: 'A demo strategy',
  category: 'general',
  version: '1.0.0',
  owner: null,
  status: 'RUNNING',
  health: 'HEALTHY',
  is_registered: true,
  config: {
    priority: 2,
    max_positions: 3,
    max_trades_per_day: 5,
    trading_session: 'ANY',
    risk_profile: 'STANDARD',
    cooldown_seconds: 300,
    execution_mode: 'PAPER',
  },
  created_at: '2026-07-24T10:00:00Z',
  updated_at: '2026-07-24T11:00:00Z',
  builder_status: 'DRAFT',
  builder_definition: null,
};

describe('strategy.model mappers', () => {
  it('toStrategyConfig maps every snake_case field to camelCase', () => {
    expect(toStrategyConfig(RAW_STRATEGY.config)).toEqual({
      priority: 2,
      maxPositions: 3,
      maxTradesPerDay: 5,
      tradingSession: 'ANY',
      riskProfile: 'STANDARD',
      cooldownSeconds: 300,
      executionMode: 'PAPER',
    });
  });

  it('toStrategy maps identifiers, status/health as-is, config, and parses dates', () => {
    const strategy = toStrategy(RAW_STRATEGY);
    expect(strategy.id).toBe('abc-123');
    expect(strategy.status).toBe('RUNNING');
    expect(strategy.health).toBe('HEALTHY');
    expect(strategy.isRegistered).toBe(true);
    expect(strategy.config.maxPositions).toBe(3);
    expect(strategy.createdAt).toEqual(new Date('2026-07-24T10:00:00Z'));
    expect(strategy.updatedAt).toEqual(new Date('2026-07-24T11:00:00Z'));
    expect(strategy.builderStatus).toBe('DRAFT');
    expect(strategy.builderDefinition).toBeNull();
  });

  it('toStrategyStatistics keeps null fields null rather than defaulting to 0', () => {
    const raw: RawStrategyStatistics = {
      strategy_name: 'Demo',
      signals_generated: 10,
      approved: null,
      rejected: null,
      executed: 4,
      success_rate: 50,
      win_ratio: 50,
      avg_holding_time_seconds: 120,
      avg_profit: 100,
      avg_loss: -40,
      last_execution: null,
    };
    const stats = toStrategyStatistics(raw);
    expect(stats.approved).toBeNull();
    expect(stats.rejected).toBeNull();
    expect(stats.lastExecution).toBeNull();
    expect(stats.executed).toBe(4);
  });

  it('toStrategyStatistics parses a present last_execution date', () => {
    const raw: RawStrategyStatistics = {
      strategy_name: 'Demo',
      signals_generated: 0,
      approved: null,
      rejected: null,
      executed: 0,
      success_rate: null,
      win_ratio: null,
      avg_holding_time_seconds: null,
      avg_profit: null,
      avg_loss: null,
      last_execution: '2026-07-24T09:00:00Z',
    };
    expect(toStrategyStatistics(raw).lastExecution).toEqual(new Date('2026-07-24T09:00:00Z'));
  });

  it('toStrategySignal keeps confidence/decisionStatus/executionStatus/currentState null when the backend sends null', () => {
    const raw: RawStrategySignal = {
      id: 'sig-1',
      timestamp: '2026-07-24T09:00:00Z',
      instrument: 'NIFTY',
      strategy_name: 'Demo',
      signal_type: 'HOLD',
      confidence: null,
      decision_status: null,
      execution_status: null,
      reason: ['always hold'],
      current_state: null,
    };
    const signal = toStrategySignal(raw);
    expect(signal.confidence).toBeNull();
    expect(signal.decisionStatus).toBeNull();
    expect(signal.executionStatus).toBeNull();
    expect(signal.reason).toEqual(['always hold']);
  });

  it('toRawConfigPatch only includes fields actually present on the patch', () => {
    expect(toRawConfigPatch({ priority: 5 })).toEqual({ priority: 5 });
    expect(toRawConfigPatch({ maxPositions: 2, cooldownSeconds: 60 })).toEqual({ max_positions: 2, cooldown_seconds: 60 });
    expect(toRawConfigPatch({})).toEqual({});
  });

  it('isRawStrategyPayload identifies a full strategy payload', () => {
    expect(isRawStrategyPayload(RAW_STRATEGY)).toBe(true);
    expect(isRawStrategyPayload({ name: 'Demo', config: {} })).toBe(false);
    expect(isRawStrategyPayload(null)).toBe(false);
  });

  it('isConfigUpdatedPayload identifies a config-only payload (no status field)', () => {
    expect(isConfigUpdatedPayload({ name: 'Demo', config: RAW_STRATEGY.config })).toBe(true);
    expect(isConfigUpdatedPayload(RAW_STRATEGY)).toBe(false);
    expect(isConfigUpdatedPayload(null)).toBe(false);
  });
});
