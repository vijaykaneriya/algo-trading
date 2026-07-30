/**
 * Verified against `backend/src/api/v1/schemas/risk.py`'s `RiskConfigResponse`/
 * `RiskConfigUpdateRequest` field-for-field. `time` fields serialize as
 * `"HH:MM:SS"` strings over JSON — kept as plain strings here, never
 * parsed into a `Date` (there's no date component to attach them to).
 *
 * `POST /risk/config` mutates a shared in-memory config immediately —
 * there is no audit call, no dry-run, no rollback endpoint. Editing this
 * is a genuinely live-impact action; see `RiskCenterService.submitConfigUpdate()`
 * and the Configuration tab's confirm-gated save flow.
 */
export interface RawRiskConfig {
  max_open_positions: number;
  max_daily_loss: number;
  max_risk_per_trade_percent: number;
  max_quantity: number;
  cooldown_minutes: number;
  max_daily_trades: number;
  trading_hours_start: string;
  trading_hours_end: string;
  market_open_time: string;
  market_close_time: string;
  market_trading_days: number[];
  max_daily_profit: number;
  max_drawdown_percent: number;
  max_portfolio_exposure_percent: number;
  max_capital_allocation_percent: number;
  max_open_orders: number;
  max_lots: number;
  max_capital_per_trade: number;
  min_premium: number;
  max_premium: number;
  allowed_instruments: string[];
  blocked_instruments: string[];
  margin_buffer_percent: number;
  max_margin_usage_percent: number;
  margin_warning_threshold_percent: number;
  max_exposure_per_instrument: number;
  max_exposure_per_underlying: number;
  max_premium_exposure: number;
  exposure_warning_threshold_percent: number;
  max_consecutive_losses: number;
  max_consecutive_wins: number;
  intraday_only: boolean;
  square_off_time: string;
  square_off_buffer_minutes: number;
  weekly_expiry_trading_allowed: boolean;
  monthly_expiry_trading_allowed: boolean;
}

export interface RiskConfig {
  maxOpenPositions: number;
  maxDailyLoss: number;
  maxRiskPerTradePercent: number;
  maxQuantity: number;
  cooldownMinutes: number;
  maxDailyTrades: number;
  tradingHoursStart: string;
  tradingHoursEnd: string;
  marketOpenTime: string;
  marketCloseTime: string;
  marketTradingDays: number[];
  maxDailyProfit: number;
  maxDrawdownPercent: number;
  maxPortfolioExposurePercent: number;
  maxCapitalAllocationPercent: number;
  maxOpenOrders: number;
  maxLots: number;
  maxCapitalPerTrade: number;
  minPremium: number;
  maxPremium: number;
  allowedInstruments: string[];
  blockedInstruments: string[];
  marginBufferPercent: number;
  maxMarginUsagePercent: number;
  marginWarningThresholdPercent: number;
  maxExposurePerInstrument: number;
  maxExposurePerUnderlying: number;
  maxPremiumExposure: number;
  exposureWarningThresholdPercent: number;
  maxConsecutiveLosses: number;
  maxConsecutiveWins: number;
  intradayOnly: boolean;
  squareOffTime: string;
  squareOffBufferMinutes: number;
  weeklyExpiryTradingAllowed: boolean;
  monthlyExpiryTradingAllowed: boolean;
}

export function toRiskConfig(raw: RawRiskConfig): RiskConfig {
  return {
    maxOpenPositions: raw.max_open_positions,
    maxDailyLoss: raw.max_daily_loss,
    maxRiskPerTradePercent: raw.max_risk_per_trade_percent,
    maxQuantity: raw.max_quantity,
    cooldownMinutes: raw.cooldown_minutes,
    maxDailyTrades: raw.max_daily_trades,
    tradingHoursStart: raw.trading_hours_start,
    tradingHoursEnd: raw.trading_hours_end,
    marketOpenTime: raw.market_open_time,
    marketCloseTime: raw.market_close_time,
    marketTradingDays: raw.market_trading_days,
    maxDailyProfit: raw.max_daily_profit,
    maxDrawdownPercent: raw.max_drawdown_percent,
    maxPortfolioExposurePercent: raw.max_portfolio_exposure_percent,
    maxCapitalAllocationPercent: raw.max_capital_allocation_percent,
    maxOpenOrders: raw.max_open_orders,
    maxLots: raw.max_lots,
    maxCapitalPerTrade: raw.max_capital_per_trade,
    minPremium: raw.min_premium,
    maxPremium: raw.max_premium,
    allowedInstruments: raw.allowed_instruments,
    blockedInstruments: raw.blocked_instruments,
    marginBufferPercent: raw.margin_buffer_percent,
    maxMarginUsagePercent: raw.max_margin_usage_percent,
    marginWarningThresholdPercent: raw.margin_warning_threshold_percent,
    maxExposurePerInstrument: raw.max_exposure_per_instrument,
    maxExposurePerUnderlying: raw.max_exposure_per_underlying,
    maxPremiumExposure: raw.max_premium_exposure,
    exposureWarningThresholdPercent: raw.exposure_warning_threshold_percent,
    maxConsecutiveLosses: raw.max_consecutive_losses,
    maxConsecutiveWins: raw.max_consecutive_wins,
    intradayOnly: raw.intraday_only,
    squareOffTime: raw.square_off_time,
    squareOffBufferMinutes: raw.square_off_buffer_minutes,
    weeklyExpiryTradingAllowed: raw.weekly_expiry_trading_allowed,
    monthlyExpiryTradingAllowed: raw.monthly_expiry_trading_allowed,
  };
}

const FIELD_MAP: Record<keyof RiskConfig, keyof RawRiskConfig> = {
  maxOpenPositions: 'max_open_positions',
  maxDailyLoss: 'max_daily_loss',
  maxRiskPerTradePercent: 'max_risk_per_trade_percent',
  maxQuantity: 'max_quantity',
  cooldownMinutes: 'cooldown_minutes',
  maxDailyTrades: 'max_daily_trades',
  tradingHoursStart: 'trading_hours_start',
  tradingHoursEnd: 'trading_hours_end',
  marketOpenTime: 'market_open_time',
  marketCloseTime: 'market_close_time',
  marketTradingDays: 'market_trading_days',
  maxDailyProfit: 'max_daily_profit',
  maxDrawdownPercent: 'max_drawdown_percent',
  maxPortfolioExposurePercent: 'max_portfolio_exposure_percent',
  maxCapitalAllocationPercent: 'max_capital_allocation_percent',
  maxOpenOrders: 'max_open_orders',
  maxLots: 'max_lots',
  maxCapitalPerTrade: 'max_capital_per_trade',
  minPremium: 'min_premium',
  maxPremium: 'max_premium',
  allowedInstruments: 'allowed_instruments',
  blockedInstruments: 'blocked_instruments',
  marginBufferPercent: 'margin_buffer_percent',
  maxMarginUsagePercent: 'max_margin_usage_percent',
  marginWarningThresholdPercent: 'margin_warning_threshold_percent',
  maxExposurePerInstrument: 'max_exposure_per_instrument',
  maxExposurePerUnderlying: 'max_exposure_per_underlying',
  maxPremiumExposure: 'max_premium_exposure',
  exposureWarningThresholdPercent: 'exposure_warning_threshold_percent',
  maxConsecutiveLosses: 'max_consecutive_losses',
  maxConsecutiveWins: 'max_consecutive_wins',
  intradayOnly: 'intraday_only',
  squareOffTime: 'square_off_time',
  squareOffBufferMinutes: 'square_off_buffer_minutes',
  weeklyExpiryTradingAllowed: 'weekly_expiry_trading_allowed',
  monthlyExpiryTradingAllowed: 'monthly_expiry_trading_allowed',
};

/**
 * Outbound `POST /risk/config` body — the inverse of `toRiskConfig()`,
 * only for the fields actually present in `diff` (the backend only
 * changes fields you send: `RiskConfigUpdateRequest.model_dump(exclude_unset=True)`).
 */
export function toRawRiskConfigUpdateRequest(diff: Partial<RiskConfig>): Partial<RawRiskConfig> {
  const raw: Partial<RawRiskConfig> = {};
  for (const key of Object.keys(diff) as (keyof RiskConfig)[]) {
    const value = diff[key];
    if (value === undefined) continue;
    const rawKey = FIELD_MAP[key];
    (raw as Record<string, unknown>)[rawKey] = value;
  }
  return raw;
}
