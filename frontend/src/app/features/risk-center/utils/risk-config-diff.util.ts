import type { RiskConfig } from '@features/risk-center/models/risk-config.model';

const FIELD_LABELS: Record<keyof RiskConfig, string> = {
  maxOpenPositions: 'Max Open Positions',
  maxDailyLoss: 'Max Daily Loss',
  maxRiskPerTradePercent: 'Max Risk Per Trade %',
  maxQuantity: 'Max Quantity',
  cooldownMinutes: 'Cooldown Minutes',
  maxDailyTrades: 'Max Daily Trades',
  tradingHoursStart: 'Trading Hours Start',
  tradingHoursEnd: 'Trading Hours End',
  marketOpenTime: 'Market Open Time',
  marketCloseTime: 'Market Close Time',
  marketTradingDays: 'Market Trading Days',
  maxDailyProfit: 'Max Daily Profit',
  maxDrawdownPercent: 'Max Drawdown %',
  maxPortfolioExposurePercent: 'Max Portfolio Exposure %',
  maxCapitalAllocationPercent: 'Max Capital Allocation %',
  maxOpenOrders: 'Max Open Orders',
  maxLots: 'Max Lots',
  maxCapitalPerTrade: 'Max Capital Per Trade',
  minPremium: 'Min Premium',
  maxPremium: 'Max Premium',
  allowedInstruments: 'Allowed Instruments',
  blockedInstruments: 'Blocked Instruments',
  marginBufferPercent: 'Margin Buffer %',
  maxMarginUsagePercent: 'Max Margin Usage %',
  marginWarningThresholdPercent: 'Margin Warning Threshold %',
  maxExposurePerInstrument: 'Max Exposure Per Instrument',
  maxExposurePerUnderlying: 'Max Exposure Per Underlying',
  maxPremiumExposure: 'Max Premium Exposure',
  exposureWarningThresholdPercent: 'Exposure Warning Threshold %',
  maxConsecutiveLosses: 'Max Consecutive Losses',
  maxConsecutiveWins: 'Max Consecutive Wins',
  intradayOnly: 'Intraday Only',
  squareOffTime: 'Square Off Time',
  squareOffBufferMinutes: 'Square Off Buffer Minutes',
  weeklyExpiryTradingAllowed: 'Weekly Expiry Trading Allowed',
  monthlyExpiryTradingAllowed: 'Monthly Expiry Trading Allowed',
};

export interface RiskConfigDiffEntry {
  field: keyof RiskConfig;
  label: string;
  before: string;
  after: string;
}

function formatValue(value: unknown): string {
  if (Array.isArray(value)) return value.length > 0 ? value.join(', ') : '(none)';
  if (typeof value === 'boolean') return value ? 'Yes' : 'No';
  return String(value);
}

function valuesEqual(a: unknown, b: unknown): boolean {
  if (Array.isArray(a) && Array.isArray(b)) {
    return a.length === b.length && a.every((v, i) => v === b[i]);
  }
  return a === b;
}

/**
 * Pure diff builder for the Configuration tab's confirm dialog — only
 * fields that actually changed appear in `patch` (sent to
 * `RiskCenterService.submitConfigUpdate()`) and `entries` (rendered as a
 * human-readable before/after list in the confirm modal).
 */
export function diffRiskConfig(original: RiskConfig, edited: RiskConfig): { patch: Partial<RiskConfig>; entries: RiskConfigDiffEntry[] } {
  const patch: Partial<RiskConfig> = {};
  const entries: RiskConfigDiffEntry[] = [];

  for (const key of Object.keys(FIELD_LABELS) as (keyof RiskConfig)[]) {
    const before = original[key];
    const after = edited[key];
    if (valuesEqual(before, after)) continue;

    (patch as Record<string, unknown>)[key] = after;
    entries.push({ field: key, label: FIELD_LABELS[key], before: formatValue(before), after: formatValue(after) });
  }

  return { patch, entries };
}
