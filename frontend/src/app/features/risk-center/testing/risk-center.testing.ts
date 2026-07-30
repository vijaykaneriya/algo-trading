import type { BrokerPosition, Wallet } from '@features/dashboard/models/broker.model';
import { toRiskConfig } from '@features/risk-center/models/risk-config.model';
import type { RawRiskConfig, RiskConfig } from '@features/risk-center/models/risk-config.model';
import type { RawRiskLimits, RawRiskLimitsResponse } from '@features/risk-center/models/risk-limits.model';
import { toRiskEngineStatus } from '@features/risk-center/models/risk-status.model';
import type { RawRiskStatus, RiskEngineStatus } from '@features/risk-center/models/risk-status.model';

/** Fixture builders for tests — every field defaults to a plausible value; pass `overrides` for what a specific test cares about. */

export function buildRawRiskConfig(overrides: Partial<RawRiskConfig> = {}): RawRiskConfig {
  return {
    max_open_positions: 5,
    max_daily_loss: 10000,
    max_risk_per_trade_percent: 2,
    max_quantity: 500,
    cooldown_minutes: 5,
    max_daily_trades: 20,
    trading_hours_start: '09:15:00',
    trading_hours_end: '15:30:00',
    market_open_time: '09:15:00',
    market_close_time: '15:30:00',
    market_trading_days: [0, 1, 2, 3, 4],
    max_daily_profit: 50000,
    max_drawdown_percent: 10,
    max_portfolio_exposure_percent: 100,
    max_capital_allocation_percent: 80,
    max_open_orders: 10,
    max_lots: 20,
    max_capital_per_trade: 100000,
    min_premium: 5,
    max_premium: 500,
    allowed_instruments: [],
    blocked_instruments: [],
    margin_buffer_percent: 20,
    max_margin_usage_percent: 80,
    margin_warning_threshold_percent: 70,
    max_exposure_per_instrument: 200000,
    max_exposure_per_underlying: 500000,
    max_premium_exposure: 100000,
    exposure_warning_threshold_percent: 80,
    max_consecutive_losses: 3,
    max_consecutive_wins: 10,
    intraday_only: true,
    square_off_time: '15:15:00',
    square_off_buffer_minutes: 5,
    weekly_expiry_trading_allowed: true,
    monthly_expiry_trading_allowed: true,
    ...overrides,
  };
}

export function buildRiskConfig(overrides: Partial<RiskConfig> = {}): RiskConfig {
  return { ...toRiskConfig(buildRawRiskConfig()), ...overrides };
}

export function buildRawRiskStatus(overrides: Partial<RawRiskStatus> = {}): RawRiskStatus {
  return {
    market_open: true,
    within_trading_hours: true,
    current_time_ist: '10:30:00',
    violations_recorded: 0,
    config: buildRawRiskConfig(),
    ...overrides,
  };
}

export function buildRiskEngineStatus(overrides: Partial<RiskEngineStatus> = {}): RiskEngineStatus {
  return { ...toRiskEngineStatus(buildRawRiskStatus()), ...overrides };
}

export function buildRawRiskLimits(overrides: Partial<RawRiskLimits> = {}): RawRiskLimits {
  return {
    remaining_daily_loss: 8000,
    remaining_daily_trades: 15,
    remaining_open_positions: 3,
    remaining_margin: 50000,
    portfolio_exposure_percent: 25,
    consecutive_losses: 0,
    consecutive_wins: 2,
    is_stale: false,
    snapshot_timestamp: '2026-07-25T10:00:00Z',
    ...overrides,
  };
}

export const RAW_RISK_LIMITS_NULL: RawRiskLimitsResponse = { limits: null };

export function buildWallet(overrides: Partial<Wallet> = {}): Wallet {
  return {
    initial_capital: 1000000,
    current_balance: 1050000,
    available_margin: 900000,
    blocked_margin: 100000,
    realised_profit: 30000,
    unrealised_profit: 5000,
    total_charges: 500,
    net_worth: 1050000,
    ...overrides,
  };
}

export function buildBrokerPosition(overrides: Partial<BrokerPosition> = {}): BrokerPosition {
  return {
    symbol: 'NIFTY-25JUL26-24000-CE',
    strategy_name: 'Demo',
    option_type: 'CE',
    expiry: '2026-07-25',
    strike_price: 24000,
    quantity: 75,
    entry_price: 150,
    current_price: 160,
    average_price: 150,
    current_pnl: 750,
    entry_time: '2026-07-25T09:20:00Z',
    status: 'OPEN',
    target_price: 200,
    stop_loss_price: 100,
    trailing_stop_price: null,
    ...overrides,
  };
}
