import type { RawStrategy } from '@features/strategy/models/strategy.model';
import type { RawStrategyDefinition } from '@features/strategy-builder/models/strategy-definition.model';
import type { RawStrategyVersion } from '@features/strategy-builder/models/strategy-version.model';

/** Fixture builders for tests — every field defaults to a plausible value; pass `overrides` for what a specific test cares about. */

export function buildRawStrategyDefinition(overrides: Partial<RawStrategyDefinition> = {}): RawStrategyDefinition {
  return {
    metadata: {
      author: 'tester',
      tags: [],
      supported_exchanges: ['NSE'],
      supported_products: [],
      supported_timeframes: [],
      paper_enabled: true,
      live_enabled: false,
      priority: 0,
    },
    market_selection: {
      exchange: 'NSE',
      segment: null,
      instrument_type: null,
      symbol: null,
      watchlist: null,
      scanner_source: null,
      trading_session: null,
      allowed_days: [],
      market_context: null,
      underlying_type: null,
      underlying: null,
      trading_instrument: null,
      option_direction: null,
      strike_selection: null,
      strike_custom_offset: null,
      expiry_selection: null,
      expiry_custom_date: null,
    },
    entry_rules: { operator: 'AND', blocks: [{ id: 'b1', type: 'EMA_CROSS', enabled: true, order: 0, params: { fastPeriod: 9, slowPeriod: 21 } }] },
    confirmation_rules: { operator: 'AND', blocks: [] },
    exit_rules: { blocks: [{ id: 'b2', type: 'FIXED_TARGET', enabled: true, order: 0, params: { percent: 2 } }] },
    ...overrides,
  };
}

export function buildRawStrategy(overrides: Partial<RawStrategy> = {}): RawStrategy {
  return {
    id: 'strategy-1',
    name: 'MyStrategy',
    description: 'A test strategy',
    category: 'trend',
    version: '1.0.0',
    owner: null,
    status: 'INITIALIZING',
    health: 'ERROR',
    is_registered: false,
    config: {
      priority: 0,
      max_positions: 1,
      max_trades_per_day: 5,
      trading_session: 'ANY',
      risk_profile: 'STANDARD',
      cooldown_seconds: 300,
      execution_mode: 'PAPER',
    },
    created_at: '2026-07-25T09:00:00Z',
    updated_at: '2026-07-25T09:00:00Z',
    builder_status: 'DRAFT',
    builder_definition: buildRawStrategyDefinition() as unknown as Record<string, unknown>,
    ...overrides,
  };
}

export function buildRawStrategyVersion(overrides: Partial<RawStrategyVersion> = {}): RawStrategyVersion {
  return {
    id: 'version-1',
    strategy_id: 'strategy-1',
    version: '1.1.0',
    definition_snapshot: buildRawStrategyDefinition(),
    builder_status_at_snapshot: 'PUBLISHED',
    change_note: 'first publish',
    created_by: 'tester',
    created_at: '2026-07-25T09:05:00Z',
    ...overrides,
  };
}
